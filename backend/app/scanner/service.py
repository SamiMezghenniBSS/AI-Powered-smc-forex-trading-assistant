import asyncio
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta, timezone
import hashlib
import logging
import re
from typing import Protocol
from uuid import uuid4

from app.analysis.multi_timeframe_schemas import (
    AnalysisParameters,
    MultiTimeframeAnalysis,
    MultiTimeframeStatus,
)
from app.analysis.smc_schemas import BreakType, StructureDirection
from app.analysis.services.multi_timeframe import MultiTimeframeAnalysisService
from app.analysis.schemas import AnalysisStatus
from app.core.multi_timeframe_config import MultiTimeframeConfig
from app.core.project_config import WatchlistConfig
from app.database.scanner_repository import (
    ScannerPersistenceError,
    SqlAlchemyScannerRepository,
)
from app.market_data.exceptions import InvalidMarketDataError, ProviderUnavailableError
from app.market_data.schemas.broker import BrokerRiskInputs
from app.market_data.symbols import normalize_mt5_symbol
from app.risk.engine import RiskManagementEngine
from app.risk.schemas import (
    AccountRiskInformation,
    BrokerSymbolSpecifications,
    RiskAssessmentRequest,
    RiskAssessmentResult,
    RiskStatus,
    TradeDirection,
)
from app.scanner.schemas import (
    ManualAnalysisResponse,
    RiskProposal,
    ScanResponse,
    ScanSymbolResult,
    SetupCandidate,
    SetupConfirmationResponse,
    SetupSummary,
    SetupStatus,
    WatchlistEntry,
)

logger = logging.getLogger(__name__)


class ScannerDisabledError(Exception):
    """Raised when watchlist scanning is disabled by project configuration."""


class SetupNotFoundError(Exception):
    """Raised when a requested setup does not exist."""


class SetupTransitionError(Exception):
    """Raised when a setup cannot transition from its current lifecycle state."""


class TimeframeConflictAcknowledgementRequired(Exception):
    """Raised when a user has not acknowledged conflicting timeframe evidence."""


class RiskInputProvider(Protocol):
    async def get_risk_inputs(self, symbol: str) -> BrokerRiskInputs: ...


class ScannerService:
    def __init__(
        self,
        analysis_service: MultiTimeframeAnalysisService,
        config: WatchlistConfig,
        repository: SqlAlchemyScannerRepository,
        risk_engine: RiskManagementEngine,
        risk_input_provider: RiskInputProvider | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.analysis_service = analysis_service
        self.config = config
        self.repository = repository
        self.risk_engine = risk_engine
        self.risk_input_provider = risk_input_provider
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._scan_lock = asyncio.Lock()
        self._confirmation_lock = asyncio.Lock()

    async def scan_once(
        self,
        limit_per_timeframe: int | None = None,
    ) -> ScanResponse:
        if not self.config.scanner.enabled:
            raise ScannerDisabledError(
                "Automatic scanning is disabled by project configuration"
            )
        selected_config = self._resolve_config(
            None,
            AnalysisParameters(history_candles=limit_per_timeframe)
            if limit_per_timeframe is not None
            else None,
        )
        async with self._scan_lock:
            scanned_at = normalize_utc(self._clock())
            self.repository.expire_setups(scanned_at)
            entries = [
                entry
                for entry in self.get_watchlist()
                if entry.enabled
            ]
            results: list[ScanSymbolResult] = []
            for entry in entries:
                results.append(
                    await self._analyze_entry(
                        entry,
                        selected_config,
                        scanned_at,
                        mode="automatic",
                    )
                )
            completed_at = normalize_utc(self._clock())
            status = (
                AnalysisStatus.COMPLETE
                if results and all(result.analysis is not None for result in results)
                else AnalysisStatus.INCOMPLETE
            )
            scan = ScanResponse(
                id=str(uuid4()),
                status=status,
                scanned_at=scanned_at,
                completed_at=completed_at,
                results=results,
                setups_detected=sum(result.setup is not None for result in results),
            )
            self.repository.save_scan(scan)
            logger.info(
                "Watchlist scan completed: id=%s status=%s symbols=%d setups=%d",
                scan.id,
                scan.status.value,
                len(scan.results),
                scan.setups_detected,
            )
            return scan

    async def analyze_manually(
        self,
        symbol: str,
        timeframe_config: MultiTimeframeConfig | None = None,
        analysis_parameters: AnalysisParameters | None = None,
        as_of: datetime | None = None,
    ) -> ManualAnalysisResponse:
        if not self.config.scanner.manual_analysis_enabled:
            raise ScannerDisabledError(
                "Manual analysis is disabled by project configuration"
            )
        now = normalize_utc(self._clock())
        requested_at = normalize_utc(as_of) if as_of is not None else now
        selected_config = self._resolve_config(
            timeframe_config,
            analysis_parameters,
        )
        canonical_symbol, broker_symbol = self._resolve_symbol(symbol)
        analysis = await self.analysis_service.analyze(
            broker_symbol,
            as_of=requested_at,
            config=selected_config,
        )
        run_id = self.repository.save_analysis(
            symbol=canonical_symbol,
            broker_symbol=broker_symbol,
            mode="manual",
            created_at=requested_at,
            completed_at=normalize_utc(self._clock()),
            result=analysis.model_dump(mode="json"),
        )
        setup = self._record_candidate(
            analysis,
            canonical_symbol,
            broker_symbol,
            selected_config,
            requested_at,
            run_id,
        )
        return ManualAnalysisResponse(
            analysis_run_id=run_id,
            analysis=analysis,
            setup=setup,
        )

    def get_watchlist(self) -> list[WatchlistEntry]:
        defaults = [
            WatchlistEntry(
                symbol=symbol,
                broker_symbol=self.config.broker_symbol_for(symbol),
                enabled=True,
            )
            for symbol in self.config.watchlist
        ]
        return self.repository.list_watchlist(defaults)

    def update_watchlist(
        self,
        entries: Sequence[WatchlistEntry],
    ) -> list[WatchlistEntry]:
        return self.repository.replace_watchlist(entries, normalize_utc(self._clock()))

    def latest_scan(self) -> ScanResponse | None:
        return self.repository.latest_scan()

    def setup_history(self, limit: int, offset: int):
        self.repository.expire_setups(normalize_utc(self._clock()))
        return self.repository.setup_history(limit, offset)

    def active_setup_count(self) -> int:
        self.repository.expire_setups(normalize_utc(self._clock()))
        return self.repository.active_setup_count()

    async def confirm_setup(
        self,
        setup_id: str,
        proposal: RiskProposal,
        acknowledge_timeframe_conflicts: bool,
        approved: bool,
    ) -> SetupConfirmationResponse:
        async with self._confirmation_lock:
            now = normalize_utc(self._clock())
            self.repository.expire_setups(now)
            setup = self.repository.get_setup(setup_id)
            if setup is None:
                raise SetupNotFoundError(f"Setup {setup_id} was not found")
            if setup.status not in {
                SetupStatus.DETECTED,
                SetupStatus.WAITING_CONFIRMATION,
            }:
                raise SetupTransitionError(
                    f"Setup in status {setup.status.value} cannot be confirmed"
                )

            analysis = MultiTimeframeAnalysis.model_validate(setup.evidence)
            if analysis.overview.conflicts and not acknowledge_timeframe_conflicts:
                raise TimeframeConflictAcknowledgementRequired(
                    "The analysis contains timeframe conflicts; acknowledge them before confirming"
                )

            risk_inputs = await self._get_risk_inputs(setup.broker_symbol)
            daily_used, active_positions = self.repository.risk_exposure(now)
            risk_request = RiskAssessmentRequest(
                symbol=setup.symbol,
                direction=setup.direction,
                entry=proposal.entry,
                stop_loss=proposal.stop_loss,
                take_profit=proposal.take_profit,
                risk_percent=proposal.risk_percent,
                daily_risk_used_percent=daily_used,
                current_theoretical_positions=active_positions,
                account=(
                    AccountRiskInformation(
                        balance=risk_inputs.balance,
                        currency=risk_inputs.account_currency,
                        captured_at=risk_inputs.captured_at,
                        source=risk_inputs.source,
                    )
                    if risk_inputs
                    else None
                ),
                symbol_specifications=(
                    BrokerSymbolSpecifications(
                        contract_size=risk_inputs.contract_size,
                        tick_size=risk_inputs.tick_size,
                        tick_value_per_lot=risk_inputs.tick_value_per_lot,
                        tick_value_currency=risk_inputs.account_currency,
                        volume_step=risk_inputs.volume_step,
                        minimum_volume=risk_inputs.minimum_volume,
                        maximum_volume=risk_inputs.maximum_volume,
                        captured_at=risk_inputs.captured_at,
                        source=risk_inputs.source,
                    )
                    if risk_inputs
                    else None
                ),
                as_of=now,
            )
            assessment = self.risk_engine.validate(risk_request)
            updated = self.repository.apply_risk_assessment(
                setup_id=setup_id,
                proposal=proposal,
                assessment=assessment,
                approved=approved,
                happened_at=now,
            )
            if updated is None:
                raise SetupNotFoundError(f"Setup {setup_id} was not found")
            return SetupConfirmationResponse(
                setup=updated,
                risk_assessment=assessment,
            )

    async def _get_risk_inputs(self, symbol: str) -> BrokerRiskInputs | None:
        if self.risk_input_provider is None:
            return None
        try:
            return await self.risk_input_provider.get_risk_inputs(symbol)
        except ProviderUnavailableError as exc:
            logger.warning("Risk data unavailable for %s: %s", symbol, exc)
        except InvalidMarketDataError as exc:
            logger.warning("Risk data invalid for %s: %s", symbol, exc)
        return None

    async def _analyze_entry(
        self,
        entry: WatchlistEntry,
        config: MultiTimeframeConfig,
        as_of: datetime,
        mode: str,
    ) -> ScanSymbolResult:
        try:
            analysis = await self.analysis_service.analyze(
                entry.broker_symbol,
                as_of=as_of,
                config=config,
            )
        except ScannerPersistenceError:
            raise
        except Exception as exc:
            logger.exception(
                "Scanner analysis failed for symbol %s (%s)",
                entry.symbol,
                entry.broker_symbol,
            )
            error = f"Analysis failed: {exc}"
            self.repository.save_analysis(
                symbol=entry.symbol,
                broker_symbol=entry.broker_symbol,
                mode=mode,
                created_at=as_of,
                completed_at=normalize_utc(self._clock()),
                result={"symbol": entry.symbol, "broker_symbol": entry.broker_symbol},
                error=error,
            )
            return ScanSymbolResult(
                symbol=entry.symbol,
                broker_symbol=entry.broker_symbol,
                error=error,
            )

        run_id = self.repository.save_analysis(
            symbol=entry.symbol,
            broker_symbol=entry.broker_symbol,
            mode=mode,
            created_at=as_of,
            completed_at=normalize_utc(self._clock()),
            result=analysis.model_dump(mode="json"),
        )
        setup = self._record_candidate(
            analysis,
            entry.symbol,
            entry.broker_symbol,
            config,
            as_of,
            run_id,
        )
        return ScanSymbolResult(
            symbol=entry.symbol,
            broker_symbol=entry.broker_symbol,
            analysis=analysis,
            setup=setup,
        )

    def _record_candidate(
        self,
        analysis: MultiTimeframeAnalysis,
        symbol: str,
        broker_symbol: str,
        config: MultiTimeframeConfig,
        as_of: datetime,
        analysis_run_id: str,
    ) -> SetupSummary | None:
        areas = next(
            (
                layer
                for layer in analysis.timeframes
                if layer.timeframe == config.areas_timeframe
            ),
            None,
        )
        if areas is None or areas.smc is None:
            return None
        confirmed_breaks = [
            event
            for event in areas.smc.structure_breaks.events
            if event.type == BreakType.BOS
        ]
        if not confirmed_breaks:
            return None
        latest_break = max(
            confirmed_breaks,
            key=lambda event: event.confirmation_timestamp,
        )
        self.repository.invalidate_opposite_setups(
            symbol=symbol,
            direction=latest_break.direction.value,
            happened_at=latest_break.confirmation_timestamp,
            reason=(
                f"A later {config.areas_timeframe.value} confirmed BOS is "
                f"{latest_break.direction.value}."
            ),
            analysis_run_id=analysis_run_id,
        )
        direction = alignment_direction(analysis.status)
        if direction is None or latest_break.direction != direction:
            return None
        now = normalize_utc(as_of)
        expires_at = latest_break.confirmation_timestamp + timedelta(
            hours=self.config.scanner.setup_expiration_hours
        )
        if expires_at <= now:
            return None
        identity = "|".join(
            (symbol, direction.value, latest_break.id)
        ).encode("utf-8")
        fingerprint = hashlib.sha256(identity).hexdigest()
        candidate = SetupCandidate(
            fingerprint=fingerprint,
            symbol=symbol,
            broker_symbol=broker_symbol,
            direction=(
                TradeDirection.LONG
                if direction == StructureDirection.BULLISH
                else TradeDirection.SHORT
            ),
            detected_at=now,
            expires_at=expires_at,
            reason=(
                f"H4/H1 are aligned {direction.value}; "
                f"{config.areas_timeframe.value} has a same-direction confirmed BOS. "
                "No trade prices were generated; explicit user review and risk validation are required."
            ),
            evidence=analysis.model_dump(mode="json"),
            analysis_run_id=analysis_run_id,
        )
        return self.repository.create_or_update_candidate(candidate)

    def _resolve_config(
        self,
        timeframe_config: MultiTimeframeConfig | None,
        analysis_parameters: AnalysisParameters | None,
    ) -> MultiTimeframeConfig:
        values = (timeframe_config or self.analysis_service.config).model_dump()
        if analysis_parameters is not None:
            overrides = analysis_parameters.model_dump(exclude_unset=True)
            values.update(
                {key: value for key, value in overrides.items() if value is not None}
            )
        return MultiTimeframeConfig.model_validate(values)

    def _resolve_symbol(self, symbol: str) -> tuple[str, str]:
        normalized = normalize_mt5_symbol(symbol)
        if re.fullmatch(r"[A-Za-z]{6}[A-Za-z0-9._-]{0,26}", normalized) is None:
            raise ValueError("Manual analysis requires a six-letter Forex pair and optional suffix")
        canonical = normalized[:6].upper()
        explicit_mapping = normalized[6:] != ""
        if explicit_mapping:
            return canonical, normalized
        entry = next(
            (item for item in self.get_watchlist() if item.symbol == canonical),
            None,
        )
        return canonical, entry.broker_symbol if entry else canonical


def alignment_direction(status: MultiTimeframeStatus) -> StructureDirection | None:
    if status == MultiTimeframeStatus.BULLISH_ALIGNMENT:
        return StructureDirection.BULLISH
    if status == MultiTimeframeStatus.BEARISH_ALIGNMENT:
        return StructureDirection.BEARISH
    return None


def normalize_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
