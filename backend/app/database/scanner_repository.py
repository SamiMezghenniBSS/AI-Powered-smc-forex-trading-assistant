from collections.abc import Callable, Sequence
from datetime import datetime, time, timezone
import logging
import threading
from typing import TypeVar
from uuid import uuid4

from sqlalchemy import Engine, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.database.base import Base
from app.database.models import (
    AnalysisRunRecord,
    ScanRunRecord,
    SetupRecord,
    SetupStatusEventRecord,
    WatchlistRecord,
)
from app.risk.schemas import RiskAssessmentResult, RiskStatus
from app.scanner.schemas import (
    ScanResponse,
    SetupCandidate,
    SetupStatusEvent,
    SetupHistoryItem,
    RiskProposal,
    SetupStatus,
    SetupSummary,
    WatchlistEntry,
)

logger = logging.getLogger(__name__)
T = TypeVar("T")


class ScannerPersistenceError(Exception):
    """Raised when scanner data cannot be read from or written to PostgreSQL."""


class SqlAlchemyScannerRepository:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._sessions = sessionmaker(engine, expire_on_commit=False)
        self._schema_lock = threading.Lock()
        self._schema_ready = False

    def list_watchlist(
        self,
        defaults: Sequence[WatchlistEntry],
    ) -> list[WatchlistEntry]:
        def read(session: Session) -> list[WatchlistEntry]:
            entries = list(
                session.scalars(
                    select(WatchlistRecord).order_by(WatchlistRecord.symbol)
                )
            )
            if not entries:
                for default in defaults:
                    session.add(
                        WatchlistRecord(
                            symbol=default.symbol,
                            broker_symbol=default.broker_symbol,
                            enabled=default.enabled,
                            updated_at=utc_now(),
                        )
                    )
                session.flush()
                entries = list(
                    session.scalars(
                        select(WatchlistRecord).order_by(WatchlistRecord.symbol)
                    )
                )
            return [
                WatchlistEntry(
                    symbol=entry.symbol,
                    broker_symbol=entry.broker_symbol,
                    enabled=entry.enabled,
                )
                for entry in entries
            ]

        return self._execute(read)

    def replace_watchlist(
        self,
        entries: Sequence[WatchlistEntry],
        updated_at: datetime,
    ) -> list[WatchlistEntry]:
        def replace(session: Session) -> list[WatchlistEntry]:
            session.query(WatchlistRecord).delete(synchronize_session=False)
            session.add_all(
                [
                    WatchlistRecord(
                        symbol=entry.symbol,
                        broker_symbol=entry.broker_symbol,
                        enabled=entry.enabled,
                        updated_at=normalize_utc(updated_at),
                    )
                    for entry in entries
                ]
            )
            session.flush()
            return list_watchlist_in_session(session)

        return self._execute(replace)

    def save_analysis(
        self,
        symbol: str,
        broker_symbol: str,
        mode: str,
        created_at: datetime,
        completed_at: datetime,
        result: dict[str, object],
        error: str | None = None,
    ) -> str:
        run_id = str(uuid4())

        def save(session: Session) -> str:
            session.add(
                AnalysisRunRecord(
                    id=run_id,
                    symbol=symbol,
                    broker_symbol=broker_symbol,
                    mode=mode,
                    status="FAILED" if error else "COMPLETE",
                    created_at=normalize_utc(created_at),
                    completed_at=normalize_utc(completed_at),
                    result_json=result,
                    error=error,
                )
            )
            return run_id

        return self._execute(save)

    def save_scan(self, scan: ScanResponse) -> None:
        def save(session: Session) -> None:
            session.add(
                ScanRunRecord(
                    id=scan.id,
                    status=scan.status.value,
                    scanned_at=normalize_utc(scan.scanned_at),
                    completed_at=normalize_utc(scan.completed_at),
                    results_json=[
                        result.model_dump(mode="json") for result in scan.results
                    ],
                    setups_detected=scan.setups_detected,
                )
            )

        self._execute(save)

    def latest_scan(self) -> ScanResponse | None:
        def read(session: Session) -> ScanResponse | None:
            record = session.scalar(
                select(ScanRunRecord)
                .order_by(ScanRunRecord.completed_at.desc())
                .limit(1)
            )
            if record is None:
                return None
            return ScanResponse(
                id=record.id,
                status=record.status,
                scanned_at=normalize_utc(record.scanned_at),
                completed_at=normalize_utc(record.completed_at),
                results=record.results_json,
                setups_detected=record.setups_detected,
            )

        return self._execute(read)

    def create_or_update_candidate(
        self,
        candidate: SetupCandidate,
    ) -> SetupSummary:
        try:
            return self._execute(
                lambda session: self._create_or_update_candidate(session, candidate)
            )
        except ScannerPersistenceError as exc:
            if not isinstance(exc.__cause__, IntegrityError):
                raise
            logger.info(
                "Concurrent scanner request created setup %s first",
                candidate.fingerprint,
            )
            return self._execute(
                lambda session: self._create_or_update_candidate(session, candidate)
            )

    def _create_or_update_candidate(
        self,
        session: Session,
        candidate: SetupCandidate,
    ) -> SetupSummary:
        timestamp = normalize_utc(candidate.detected_at)
        setup = session.scalar(
            select(SetupRecord).where(
                SetupRecord.fingerprint == candidate.fingerprint
            )
        )
        if setup is None:
            setup = SetupRecord(
                id=str(uuid4()),
                fingerprint=candidate.fingerprint,
                symbol=candidate.symbol,
                broker_symbol=candidate.broker_symbol,
                direction=candidate.direction.value,
                status=SetupStatus.DETECTED.value,
                detected_at=timestamp,
                last_seen_at=timestamp,
                expires_at=normalize_utc(candidate.expires_at),
                reason=candidate.reason,
                evidence_json=candidate.evidence,
                analysis_run_id=candidate.analysis_run_id,
            )
            session.add(setup)
            session.flush()
            self._record_transition(
                session,
                setup,
                None,
                SetupStatus.DETECTED,
                timestamp,
                candidate.reason,
                candidate.analysis_run_id,
            )
        else:
            setup.last_seen_at = max(
                normalize_utc(setup.last_seen_at),
                timestamp,
            )
            setup.evidence_json = candidate.evidence
            setup.reason = candidate.reason
            setup.analysis_run_id = candidate.analysis_run_id
            if setup.status == SetupStatus.DETECTED.value:
                self._transition(
                    session,
                    setup,
                    SetupStatus.WAITING_CONFIRMATION,
                    timestamp,
                    "The same closed-candle setup remains present; awaiting your review.",
                    candidate.analysis_run_id,
                )
        return setup_summary(setup)

    def invalidate_opposite_setups(
        self,
        symbol: str,
        direction: str,
        happened_at: datetime,
        reason: str,
        analysis_run_id: str,
    ) -> int:
        timestamp = normalize_utc(happened_at)
        if direction == "BULLISH":
            matching_direction = "LONG"
        elif direction == "BEARISH":
            matching_direction = "SHORT"
        else:
            raise ValueError("Invalidating direction must be bullish or bearish")

        def invalidate(session: Session) -> int:
            active_statuses = [
                SetupStatus.DETECTED.value,
                SetupStatus.WAITING_CONFIRMATION.value,
                SetupStatus.CONFIRMED.value,
            ]
            setups = list(
                session.scalars(
                    select(SetupRecord).where(
                        SetupRecord.symbol == symbol,
                        SetupRecord.direction != matching_direction,
                        SetupRecord.status.in_(active_statuses),
                        SetupRecord.detected_at < timestamp,
                    )
                )
            )
            for setup in setups:
                self._transition(
                    session,
                    setup,
                    SetupStatus.INVALIDATED,
                    timestamp,
                    reason,
                    analysis_run_id,
                )
            return len(setups)

        return self._execute(invalidate)

    def expire_setups(self, now: datetime) -> int:
        timestamp = normalize_utc(now)

        def expire(session: Session) -> int:
            active_statuses = [
                SetupStatus.DETECTED.value,
                SetupStatus.WAITING_CONFIRMATION.value,
                SetupStatus.CONFIRMED.value,
            ]
            setups = list(
                session.scalars(
                    select(SetupRecord).where(
                        SetupRecord.status.in_(active_statuses),
                        SetupRecord.expires_at <= timestamp,
                    )
                )
            )
            for setup in setups:
                self._transition(
                    session,
                    setup,
                    SetupStatus.EXPIRED,
                    timestamp,
                    "The setup exceeded its configured review lifetime.",
                    None,
                )
            return len(setups)

        return self._execute(expire)

    def get_setup(self, setup_id: str) -> SetupSummary | None:
        def read(session: Session) -> SetupSummary | None:
            setup = session.get(SetupRecord, setup_id)
            return setup_summary(setup) if setup is not None else None

        return self._execute(read)

    def apply_risk_assessment(
        self,
        setup_id: str,
        proposal: RiskProposal,
        assessment: RiskAssessmentResult,
        approved: bool,
        happened_at: datetime,
    ) -> SetupSummary | None:
        timestamp = normalize_utc(happened_at)

        def update(session: Session) -> SetupSummary | None:
            setup = session.get(SetupRecord, setup_id)
            if setup is None:
                return None
            assessment_json = assessment.model_dump(mode="json")
            proposal_json = proposal.model_dump(mode="json")
            setup.risk_status = assessment.status.value
            setup.risk_assessment_json = assessment_json
            setup.risk_percent = assessment.risk_percent
            setup.proposal_json = proposal_json
            if assessment.status in {
                RiskStatus.INVALID,
                RiskStatus.RISK_LIMIT_EXCEEDED,
            }:
                self._transition(
                    session,
                    setup,
                    SetupStatus.REJECTED,
                    timestamp,
                    "; ".join(assessment.rejection_reasons),
                    None,
                    assessment_json,
                    proposal_json,
                )
            elif assessment.status == RiskStatus.INSUFFICIENT_DATA:
                setup.reason = "; ".join(assessment.rejection_reasons)
                self._transition(
                    session,
                    setup,
                    SetupStatus.WAITING_CONFIRMATION,
                    timestamp,
                    setup.reason,
                    None,
                    assessment_json,
                    proposal_json,
                )
            elif approved:
                self._transition(
                    session,
                    setup,
                    SetupStatus.CONFIRMED,
                    timestamp,
                    "Risk assessment passed and the user explicitly confirmed this theoretical setup.",
                    None,
                    assessment_json,
                    proposal_json,
                )
            else:
                setup.reason = "Risk assessment passed; explicit user confirmation is still required."
                self._transition(
                    session,
                    setup,
                    SetupStatus.WAITING_CONFIRMATION,
                    timestamp,
                    setup.reason,
                    None,
                    assessment_json,
                    proposal_json,
                )
            return setup_summary(setup)

        return self._execute(update)

    def risk_exposure(self, now: datetime) -> tuple[float, int]:
        timestamp = normalize_utc(now)
        day_start = datetime.combine(timestamp.date(), time.min, tzinfo=timezone.utc)

        def read(session: Session) -> tuple[float, int]:
            daily = session.scalar(
                select(func.coalesce(func.sum(SetupRecord.risk_percent), 0.0))
                .join(
                    SetupStatusEventRecord,
                    SetupStatusEventRecord.setup_id == SetupRecord.id,
                )
                .where(
                    SetupStatusEventRecord.status == SetupStatus.CONFIRMED.value,
                    SetupStatusEventRecord.happened_at >= day_start,
                    SetupStatusEventRecord.happened_at <= timestamp,
                )
            )
            current = session.scalar(
                select(func.count())
                .select_from(SetupRecord)
                .where(SetupRecord.status == SetupStatus.CONFIRMED.value)
            )
            return float(daily or 0.0), int(current or 0)

        return self._execute(read)

    def setup_history(self, limit: int, offset: int) -> list[SetupHistoryItem]:
        def read(session: Session) -> list[SetupHistoryItem]:
            setups = list(
                session.scalars(
                    select(SetupRecord)
                    .order_by(SetupRecord.detected_at.desc(), SetupRecord.id)
                    .limit(limit)
                    .offset(offset)
                )
            )
            items: list[SetupHistoryItem] = []
            for setup in setups:
                events = list(
                    session.scalars(
                        select(SetupStatusEventRecord)
                        .where(SetupStatusEventRecord.setup_id == setup.id)
                        .order_by(SetupStatusEventRecord.happened_at)
                    )
                )
                summary = setup_summary(setup)
                items.append(
                    SetupHistoryItem(
                        **summary.model_dump(),
                        events=[
                            SetupStatusEvent(
                                status=event.status,
                                previous_status=event.previous_status,
                                happened_at=normalize_utc(event.happened_at),
                                reason=event.reason,
                                proposal=(
                                    RiskProposal.model_validate(event.proposal_json)
                                    if event.proposal_json
                                    else None
                                ),
                                risk_assessment=(
                                    RiskAssessmentResult.model_validate(
                                        event.risk_assessment_json
                                    )
                                    if event.risk_assessment_json
                                    else None
                                ),
                            )
                            for event in events
                        ],
                    )
                )
            return items

        return self._execute(read)

    def active_setup_count(self) -> int:
        def read(session: Session) -> int:
            return int(
                session.scalar(
                    select(func.count())
                    .select_from(SetupRecord)
                    .where(
                        SetupRecord.status.in_(
                            [
                                SetupStatus.DETECTED.value,
                                SetupStatus.WAITING_CONFIRMATION.value,
                                SetupStatus.CONFIRMED.value,
                            ]
                        )
                    )
                )
                or 0
            )

        return self._execute(read)

    def _transition(
        self,
        session: Session,
        setup: SetupRecord,
        status: SetupStatus,
        happened_at: datetime,
        reason: str,
        analysis_run_id: str | None,
        risk_assessment: dict[str, object] | None = None,
        proposal: dict[str, object] | None = None,
    ) -> None:
        if setup.status == status.value:
            setup.reason = reason
            if risk_assessment is None:
                return
            self._record_transition(
                session,
                setup,
                status,
                status,
                happened_at,
                reason,
                analysis_run_id,
                risk_assessment,
                proposal,
            )
            return
        previous = SetupStatus(setup.status)
        setup.status = status.value
        setup.reason = reason
        self._record_transition(
            session,
            setup,
            previous,
            status,
            happened_at,
            reason,
            analysis_run_id,
            risk_assessment,
            proposal,
        )

    @staticmethod
    def _record_transition(
        session: Session,
        setup: SetupRecord,
        previous: SetupStatus | None,
        status: SetupStatus,
        happened_at: datetime,
        reason: str,
        analysis_run_id: str | None,
        risk_assessment: dict[str, object] | None = None,
        proposal: dict[str, object] | None = None,
    ) -> None:
        session.add(
            SetupStatusEventRecord(
                id=str(uuid4()),
                setup_id=setup.id,
                previous_status=previous.value if previous else None,
                status=status.value,
                happened_at=normalize_utc(happened_at),
                reason=reason,
                proposal_json=proposal,
                analysis_run_id=analysis_run_id,
                risk_assessment_json=risk_assessment,
            )
        )

    def _execute(self, action: Callable[[Session], T]) -> T:
        self._ensure_schema()
        try:
            with self._sessions.begin() as session:
                return action(session)
        except SQLAlchemyError as exc:
            raise ScannerPersistenceError(
                "Scanner persistence is unavailable; verify the PostgreSQL connection."
            ) from exc

    def _ensure_schema(self) -> None:
        if self._schema_ready:
            return
        with self._schema_lock:
            if self._schema_ready:
                return
            try:
                Base.metadata.create_all(self._engine)
            except SQLAlchemyError as exc:
                raise ScannerPersistenceError(
                    "Scanner persistence is unavailable; verify the PostgreSQL connection."
                ) from exc
            self._schema_ready = True


def list_watchlist_in_session(session: Session) -> list[WatchlistEntry]:
    return [
        WatchlistEntry(
            symbol=entry.symbol,
            broker_symbol=entry.broker_symbol,
            enabled=entry.enabled,
        )
        for entry in session.scalars(
            select(WatchlistRecord).order_by(WatchlistRecord.symbol)
        )
    ]


def setup_summary(setup: SetupRecord) -> SetupSummary:
    return SetupSummary(
        id=setup.id,
        symbol=setup.symbol,
        broker_symbol=setup.broker_symbol,
        direction=setup.direction,
        status=setup.status,
        detected_at=normalize_utc(setup.detected_at),
        last_seen_at=normalize_utc(setup.last_seen_at),
        expires_at=normalize_utc(setup.expires_at),
        risk_status=setup.risk_status,
        proposal=(
            RiskProposal.model_validate(setup.proposal_json)
            if setup.proposal_json
            else None
        ),
        reason=setup.reason,
        evidence=setup.evidence_json,
    )


def normalize_utc(value: datetime) -> datetime:
    return (
        value.replace(tzinfo=timezone.utc)
        if value.tzinfo is None
        else value.astimezone(timezone.utc)
    )


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
