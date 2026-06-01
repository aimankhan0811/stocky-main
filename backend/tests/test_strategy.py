from app.schemas import StrategySpec
from app.services.strategy import validate_strategy_spec


def test_validate_rejects_bad_sma_windows():
    spec = StrategySpec(
        name="Bad SMA",
        kind="sma_cross",
        thesis="A bad test strategy with invalid windows.",
        universe=["AAPL"],
        parameters={"fast_window": 80, "slow_window": 20},
        entry_rule="fast above slow",
        exit_rule="fast below slow",
    )

    result = validate_strategy_spec(spec)

    assert result["valid"] is False
    assert "fast_window must be smaller" in result["errors"][0]


def test_validate_accepts_rsi_reversion():
    spec = StrategySpec(
        name="RSI Test",
        kind="rsi_reversion",
        thesis="Oversold liquid stocks may rebound over short horizons.",
        universe=["msft", "AAPL", "MSFT"],
        parameters={"rsi_window": 14, "entry_rsi": 30, "exit_rsi": 55},
        entry_rule="rsi below 30",
        exit_rule="rsi above 55",
    )

    result = validate_strategy_spec(spec)

    assert result["valid"] is True
    assert result["spec"]["universe"] == ["AAPL", "MSFT"]

