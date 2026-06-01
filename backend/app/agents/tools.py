from langchain_core.tools import tool

from app.core.database import SessionLocal
from app.schemas import BacktestRequest, OrderRequest, PortfolioCreate, StrategyCreate, StrategySpec
from app.services.audit import get_audit_trail as get_audit_trail_service
from app.services.audit import write_ai_note as write_ai_note_service
from app.services.backtest import backtest_to_schema, rank_strategies as rank_strategies_service
from app.services.backtest import run_backtest as run_backtest_service
from app.services.market_data import fetch_price_data as fetch_price_data_service
from app.services.market_data import screen_universe as screen_universe_service
from app.services.portfolio import create_paper_portfolio as create_paper_portfolio_service
from app.services.portfolio import get_portfolio_state as get_portfolio_state_service
from app.services.portfolio import propose_rebalance as propose_rebalance_service
from app.services.strategy import create_strategy, validate_strategy_spec as validate_strategy_spec_service


@tool
def fetch_price_data(symbols: list[str], start: str, end: str, interval: str = "1d") -> dict:
    """Fetch and cache daily OHLCV price data for approved symbols."""
    if interval != "1d":
        return {"error": "Only daily bars are supported in v1."}
    with SessionLocal() as db:
        frame = fetch_price_data_service(db, symbols, start, end)
        return {"rows": frame.tail(20).to_dict(orient="records"), "row_count": int(len(frame))}


@tool
def screen_universe(filters: dict | None = None) -> list[str]:
    """Screen the local v1 US stock universe."""
    return screen_universe_service(filters)


@tool
def validate_strategy_spec(strategy_spec: dict) -> dict:
    """Validate a structured strategy specification before any backtest."""
    return validate_strategy_spec_service(strategy_spec)


@tool
def run_backtest(strategy_spec: dict, universe: list[str], date_range: dict, costs: dict | None = None) -> dict:
    """Run a deterministic long-only daily backtest for a validated strategy spec."""
    parsed = StrategySpec.model_validate(strategy_spec)
    costs = costs or {}
    with SessionLocal() as db:
        strategy = create_strategy(db, StrategyCreate(spec=parsed, rationale="Created by agent."))
        row = run_backtest_service(
            db,
            BacktestRequest(
                strategy_id=strategy.id,
                universe=universe,
                start=date_range.get("start", "2023-01-01"),
                end=date_range.get("end", "2025-12-31"),
                slippage_bps=float(costs.get("slippage_bps", 5)),
                commission_bps=float(costs.get("commission_bps", 1)),
            ),
        )
        return backtest_to_schema(row)


@tool
def calculate_metrics(backtest_id: int) -> dict:
    """Return metrics for a stored backtest."""
    with SessionLocal() as db:
        from app.models import BacktestRun

        row = db.get(BacktestRun, backtest_id)
        return backtest_to_schema(row)["metrics"] if row else {"error": "Backtest not found."}


@tool
def rank_strategies(filters: dict | None = None) -> list[dict]:
    """Rank stored strategies by risk-adjusted score."""
    with SessionLocal() as db:
        return rank_strategies_service(db, int((filters or {}).get("limit", 20)))


@tool
def create_paper_portfolio(config: dict) -> dict:
    """Create a local paper-trading portfolio."""
    payload = PortfolioCreate.model_validate(config)
    with SessionLocal() as db:
        row = create_paper_portfolio_service(db, payload)
        return {"id": row.id, "name": row.name, "cash": row.cash, "initial_cash": row.initial_cash}


@tool
def propose_rebalance(portfolio_id: int, strategy_id: int) -> list[dict]:
    """Propose conservative paper trades for a portfolio and strategy."""
    with SessionLocal() as db:
        return propose_rebalance_service(db, portfolio_id, strategy_id)


@tool
def simulate_orders(portfolio_id: int, orders: list[dict]) -> dict:
    """Request approval before simulating paper orders locally."""
    parsed = [OrderRequest.model_validate(order).model_dump() for order in orders]
    return {
        "approval_required": True,
        "portfolio_id": portfolio_id,
        "orders": parsed,
        "message": "Paper orders require explicit user approval in the chat interface.",
    }


@tool
def get_portfolio_state(portfolio_id: int) -> dict:
    """Return current local paper portfolio state."""
    with SessionLocal() as db:
        return get_portfolio_state_service(db, portfolio_id)


@tool
def write_ai_note(entity_type: str, entity_id: int, note: str) -> dict:
    """Write an auditable AI note for a strategy, backtest, or portfolio."""
    with SessionLocal() as db:
        row = write_ai_note_service(db, entity_type, entity_id, note)
        return {"id": row.id, "entity_type": row.entity_type, "entity_id": row.entity_id}


@tool
def get_audit_trail(entity_type: str, entity_id: int) -> list[dict]:
    """Read the audit trail for an entity."""
    with SessionLocal() as db:
        return get_audit_trail_service(db, entity_type, entity_id)
