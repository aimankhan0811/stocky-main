import json

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.models import Strategy
from app.schemas import StrategyCreate, StrategySpec
from app.services.audit import log_event


REQUIRED_PARAMS = {
    "sma_cross": {"fast_window", "slow_window"},
    "rsi_reversion": {"rsi_window", "entry_rsi", "exit_rsi"},
    "momentum_breakout": {"lookback_window", "hold_days"},
}


def default_strategy_from_prompt(prompt: str, universe: list[str] | None = None) -> StrategySpec:
    text = prompt.lower()
    symbols = universe or ["AAPL", "MSFT", "NVDA", "SPY"]
    if "rsi" in text or "mean" in text or "reversion" in text:
        return StrategySpec(
            name="RSI Mean Reversion",
            kind="rsi_reversion",
            thesis="Liquid US stocks can rebound after short-term oversold conditions.",
            universe=symbols,
            parameters={"rsi_window": 14, "entry_rsi": 35, "exit_rsi": 55},
            entry_rule="Enter when RSI is below the entry threshold.",
            exit_rule="Exit when RSI recovers above the exit threshold.",
        )
    if "breakout" in text or "momentum" in text:
        return StrategySpec(
            name="Momentum Breakout",
            kind="momentum_breakout",
            thesis="Large liquid stocks with fresh highs may continue trending over short horizons.",
            universe=symbols,
            parameters={"lookback_window": 50, "hold_days": 10},
            entry_rule="Enter when close breaks above the prior lookback high.",
            exit_rule="Exit after the configured holding period or when momentum fades.",
        )
    return StrategySpec(
        name="SMA Trend Follow",
        kind="sma_cross",
        thesis="Daily trend-following can capture persistent moves in liquid US stocks.",
        universe=symbols,
        parameters={"fast_window": 20, "slow_window": 80},
        entry_rule="Enter when fast SMA crosses above slow SMA.",
        exit_rule="Exit when fast SMA crosses below slow SMA.",
    )


def validate_strategy_spec(spec: StrategySpec | dict) -> dict:
    try:
        parsed = spec if isinstance(spec, StrategySpec) else StrategySpec.model_validate(spec)
    except ValidationError as exc:
        return {"valid": False, "errors": [str(error["msg"]) for error in exc.errors()]}
    missing = REQUIRED_PARAMS[parsed.kind] - set(parsed.parameters)
    errors = [f"Missing required parameter: {param}" for param in sorted(missing)]
    if parsed.kind == "sma_cross":
        fast = float(parsed.parameters.get("fast_window", 0))
        slow = float(parsed.parameters.get("slow_window", 0))
        if fast >= slow:
            errors.append("fast_window must be smaller than slow_window.")
    if parsed.kind == "rsi_reversion":
        if float(parsed.parameters.get("entry_rsi", 0)) >= float(parsed.parameters.get("exit_rsi", 0)):
            errors.append("entry_rsi must be below exit_rsi.")
    return {"valid": not errors, "errors": errors, "spec": parsed.model_dump()}


def create_strategy(db: Session, payload: StrategyCreate) -> Strategy:
    validation = validate_strategy_spec(payload.spec)
    if not validation["valid"]:
        raise ValueError("; ".join(validation["errors"]))
    row = Strategy(
        name=payload.spec.name,
        status="validated",
        spec_json=payload.spec.model_dump_json(),
        rationale=payload.rationale,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_event(db, "strategy", row.id, "strategy_created", {"name": row.name})
    return row


def strategy_to_schema(row: Strategy) -> dict:
    return {
        "id": row.id,
        "name": row.name,
        "status": row.status,
        "spec": json.loads(row.spec_json),
        "rationale": row.rationale,
    }

