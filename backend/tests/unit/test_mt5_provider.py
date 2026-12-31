from datetime import datetime, timedelta, timezone
from asyncio import run
from types import SimpleNamespace

import pytest

from app.market_data.exceptions import InvalidMarketDataError, ProviderUnavailableError
from app.market_data.models import TimeFrame
from app.market_data.providers import metatrader5
from app.market_data.providers.metatrader5 import MetaTrader5Provider

NOW = datetime(2026, 1, 1, 12, 6, tzinfo=timezone.utc)


def rate(timestamp: datetime) -> dict[str, float | int]:
    return {
        "time": int(timestamp.timestamp()),
        "open": 1.1,
        "high": 1.101,
        "low": 1.099,
        "close": 1.1005,
        "tick_volume": 25,
    }


def terminal(rates: object, initialized: bool = True) -> SimpleNamespace:
    return SimpleNamespace(
        TIMEFRAME_M5=5,
        initialize=lambda: initialized,
        last_error=lambda: (1, "terminal offline"),
        symbol_info=lambda symbol: SimpleNamespace(name=symbol, visible=True),
        copy_rates_range=lambda *args: rates,
        copy_rates_from=lambda *args: rates,
        shutdown=lambda: True,
    )


def diagnostic_terminal(**values: object) -> SimpleNamespace:
    defaults = {
        "initialize": lambda: True,
        "last_error": lambda: (1, "terminal offline"),
        "shutdown": lambda: True,
        "symbol_info": lambda symbol: SimpleNamespace(name=symbol, visible=True),
        "terminal_info": lambda: SimpleNamespace(
            connected=True,
            name="MetaTrader 5",
            company="MetaQuotes",
            version="5.00",
            build=5000,
        ),
        "account_info": lambda: SimpleNamespace(
            currency="USD",
            leverage=100,
            trade_mode=0,
            login=12345678,
            password="must-not-leak",
            server="private-server",
            balance=10000.0,
        ),
        "ACCOUNT_TRADE_MODE_DEMO": 0,
        "ACCOUNT_TRADE_MODE_CONTEST": 1,
        "ACCOUNT_TRADE_MODE_REAL": 2,
        "symbols_get": lambda: [
            SimpleNamespace(
                name="EURUSD",
                description="Euro vs US Dollar",
                visible=True,
                digits=5,
                currency_base="EUR",
                currency_profit="USD",
            ),
            SimpleNamespace(
                name="EURUSD.a",
                description="Broker suffix symbol",
                visible=False,
                digits=5,
                currency_base="EUR",
                currency_profit="USD",
            ),
        ],
    }
    defaults.update(values)
    return SimpleNamespace(**defaults)


def test_mt5_reads_only_closed_history_and_normalizes_utc(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    start = NOW - timedelta(minutes=11)
    fake_terminal = terminal(
        [
            rate(start),
            rate(start + timedelta(minutes=5)),
            rate(start + timedelta(minutes=10)),
        ]
    )
    monkeypatch.setattr(metatrader5, "import_module", lambda name: fake_terminal)
    provider = MetaTrader5Provider(clock=lambda: NOW)

    candles = run(
        provider.get_historical_ohlc(
            "eurusd",
            TimeFrame.M5,
            start,
            NOW,
        )
    )

    assert [item.timestamp for item in candles] == [
        start,
        start + timedelta(minutes=5),
    ]
    assert all(item.timestamp.tzinfo == timezone.utc for item in candles)
    assert all(item.symbol == "EURUSD" for item in candles)


def test_mt5_terminal_failure_is_explicit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        metatrader5,
        "import_module",
        lambda name: terminal([], initialized=False),
    )
    provider = MetaTrader5Provider(clock=lambda: NOW)

    with pytest.raises(ProviderUnavailableError, match="terminal is unavailable"):
        run(
            provider.get_historical_ohlc(
                "EURUSD",
                TimeFrame.M5,
                NOW - timedelta(minutes=5),
                NOW,
            )
        )


def test_mt5_malformed_ohlc_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    malformed = rate(NOW - timedelta(minutes=10))
    malformed["low"] = 1.102
    monkeypatch.setattr(
        metatrader5,
        "import_module",
        lambda name: terminal([malformed]),
    )
    provider = MetaTrader5Provider(clock=lambda: NOW)

    with pytest.raises(InvalidMarketDataError, match="malformed OHLC"):
        run(
            provider.get_historical_ohlc(
                "EURUSD",
                TimeFrame.M5,
                NOW - timedelta(minutes=10),
                NOW,
            )
        )


def test_mt5_historical_request_rejects_unknown_symbol(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_terminal = terminal([])
    fake_terminal.symbol_info = lambda symbol: None
    monkeypatch.setattr(metatrader5, "import_module", lambda name: fake_terminal)
    provider = MetaTrader5Provider(clock=lambda: NOW)

    with pytest.raises(InvalidMarketDataError, match="does not provide symbol"):
        run(
            provider.get_historical_ohlc(
                "EURUSD.unknown",
                TimeFrame.M5,
                NOW - timedelta(minutes=10),
                NOW,
            )
        )


def test_mt5_limit_requests_an_extra_rate_for_the_forming_candle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requested: list[tuple[int, int]] = []
    rates = [
        rate(NOW - timedelta(minutes=15)),
        rate(NOW - timedelta(minutes=10)),
        rate(NOW - timedelta(minutes=5)),
        rate(NOW),
    ]
    fake_terminal = diagnostic_terminal()
    fake_terminal.TIMEFRAME_M5 = 5
    fake_terminal.copy_rates_from_pos = (
        lambda symbol, timeframe, position, count: (
            requested.append((position, count)) or rates
        )
    )
    monkeypatch.setattr(metatrader5, "import_module", lambda name: fake_terminal)
    provider = MetaTrader5Provider(clock=lambda: NOW)

    candles = run(
        provider.get_historical_ohlc(
            "EURUSD",
            TimeFrame.M5,
            NOW - timedelta(minutes=20),
            NOW,
            limit=2,
        )
    )

    assert requested == [(1, 3)]
    assert len(candles) == 2
    assert candles[-1].timestamp == NOW - timedelta(minutes=5)


def test_mt5_health_and_terminal_info_return_safe_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        metatrader5,
        "import_module",
        lambda name: diagnostic_terminal(),
    )
    provider = MetaTrader5Provider(clock=lambda: NOW)

    health = run(provider.health_check())
    info = run(provider.get_terminal_info())

    assert health.connected is True
    assert health.terminal_name == "MetaTrader 5"
    assert info.company == "MetaQuotes"
    assert not {"path", "login", "server", "email"} & set(info.model_dump())


def test_mt5_account_info_omits_account_identifiers_and_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        metatrader5,
        "import_module",
        lambda name: diagnostic_terminal(),
    )
    provider = MetaTrader5Provider(clock=lambda: NOW)

    account = run(provider.get_account_info())
    account_json = account.model_dump_json()

    assert account.currency == "USD"
    assert account.leverage == 100
    assert account.trade_mode == "demo"
    assert set(account.model_dump()) == {"currency", "leverage", "trade_mode"}
    assert "must-not-leak" not in account_json
    assert "12345678" not in account_json
    assert "private-server" not in account_json


def test_mt5_risk_inputs_are_read_only_and_omit_account_identifiers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_terminal = diagnostic_terminal(
        symbol_info=lambda symbol: SimpleNamespace(
            name=symbol,
            trade_contract_size=100_000,
            trade_tick_size=0.00001,
            trade_tick_value=1.0,
            volume_step=0.01,
            volume_min=0.01,
            volume_max=100.0,
        )
    )
    monkeypatch.setattr(metatrader5, "import_module", lambda name: fake_terminal)
    provider = MetaTrader5Provider(clock=lambda: NOW)

    inputs = run(provider.get_risk_inputs("EURUSD.a"))
    serialized = inputs.model_dump_json()

    assert inputs.balance == 10_000
    assert inputs.account_currency == "USD"
    assert inputs.contract_size == 100_000
    assert inputs.tick_value_per_lot == 1.0
    assert inputs.captured_at == NOW
    assert "must-not-leak" not in serialized
    assert "12345678" not in serialized
    assert "private-server" not in serialized


def test_mt5_rejects_inconsistent_risk_volume_limits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_terminal = diagnostic_terminal(
        symbol_info=lambda symbol: SimpleNamespace(
            name=symbol,
            trade_contract_size=100_000,
            trade_tick_size=0.00001,
            trade_tick_value=1.0,
            volume_step=0.01,
            volume_min=1.0,
            volume_max=0.1,
        )
    )
    monkeypatch.setattr(metatrader5, "import_module", lambda name: fake_terminal)
    provider = MetaTrader5Provider(clock=lambda: NOW)

    with pytest.raises(InvalidMarketDataError, match="invalid account or symbol"):
        run(provider.get_risk_inputs("EURUSD"))


def test_mt5_lists_symbols_with_suffix_and_checks_selection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected: list[str] = []
    symbols = diagnostic_terminal().symbols_get()
    assert symbols is not None

    def symbol_info(symbol: str) -> SimpleNamespace | None:
        for item in symbols:
            if item.name == symbol:
                return SimpleNamespace(
                    name=item.name,
                    visible=item.visible or symbol in selected,
                )
        return None

    fake_terminal = diagnostic_terminal(
        symbol_info=symbol_info,
        symbol_select=lambda symbol, enable: selected.append(symbol) or enable,
    )
    monkeypatch.setattr(metatrader5, "import_module", lambda name: fake_terminal)
    provider = MetaTrader5Provider(clock=lambda: NOW)

    available = run(provider.get_available_symbols(limit=10))
    before_selection = run(provider.check_symbol("eurusd.a"))
    after_selection = run(
        provider.check_symbol("EURUSD.a", select_if_needed=True)
    )

    assert [item.symbol for item in available] == ["EURUSD", "EURUSD.a"]
    assert before_selection.available is True
    assert before_selection.selected is False
    assert after_selection.selected is True
    assert after_selection.selection_attempted is True
    assert selected == ["EURUSD.a"]


def test_mt5_reports_unknown_symbols_and_rejects_invalid_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_terminal = diagnostic_terminal(
        symbol_info=lambda symbol: None,
    )
    monkeypatch.setattr(metatrader5, "import_module", lambda name: fake_terminal)
    provider = MetaTrader5Provider(clock=lambda: NOW)

    unavailable = run(provider.check_symbol("EURUSD.missing"))
    assert unavailable.available is False
    assert unavailable.selected is False

    with pytest.raises(InvalidMarketDataError, match="unsupported characters"):
        run(
            provider.check_symbol(
                "EUR/USD",
            )
        )


def test_mt5_health_rejects_disconnected_terminal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    disconnected = diagnostic_terminal(
        terminal_info=lambda: SimpleNamespace(
            connected=False,
            name="MetaTrader 5",
            company="MetaQuotes",
            version="5.00",
            build=5000,
        )
    )
    monkeypatch.setattr(metatrader5, "import_module", lambda name: disconnected)
    provider = MetaTrader5Provider(clock=lambda: NOW)

    with pytest.raises(ProviderUnavailableError, match="not connected"):
        run(provider.health_check())
