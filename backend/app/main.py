from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.chat import read_chat_session, resolve_chat_approval, stream_chat_turn
from app.agents.supervisor import run_supervisor_task
from app.core.config import get_settings
from app.core.database import get_db, init_db
from app.models import BacktestRun, PaperPortfolio, Strategy
from app.schemas import (
    AgentRunRequest,
    AgentRunResponse,
    BacktestRead,
    BacktestRequest,
    ChatApprovalRequest,
    ChatSessionRead,
    ChatStreamRequest,
    FetchPriceRequest,
    PortfolioCreate,
    SimulateOrdersRequest,
    StrategyCreate,
    StrategyRead,
)
from app.services.backtest import backtest_to_schema, rank_strategies, run_backtest
from app.services.market_data import fetch_price_data, screen_universe
from app.services.portfolio import create_paper_portfolio, get_portfolio_state, simulate_orders
from app.services.strategy import create_strategy, strategy_to_schema, validate_strategy_spec

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "app": settings.app_name}


@app.post("/api/universe/screen")
def api_screen_universe(filters: dict | None = None) -> list[str]:
    return screen_universe(filters)


@app.post("/api/prices/fetch")
def api_fetch_prices(payload: FetchPriceRequest, db: Session = Depends(get_db)) -> dict:
    frame = fetch_price_data(db, payload.symbols, payload.start, payload.end)
    return {"row_count": int(len(frame)), "rows": frame.tail(200).to_dict(orient="records")}


@app.post("/api/strategies", response_model=StrategyRead)
def api_create_strategy(payload: StrategyCreate, db: Session = Depends(get_db)) -> dict:
    validation = validate_strategy_spec(payload.spec)
    if not validation["valid"]:
        raise HTTPException(status_code=422, detail=validation["errors"])
    return strategy_to_schema(create_strategy(db, payload))


@app.get("/api/strategies", response_model=list[StrategyRead])
def api_list_strategies(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(Strategy).order_by(Strategy.created_at.desc())).all()
    return [strategy_to_schema(row) for row in rows]


@app.post("/api/backtests", response_model=BacktestRead)
def api_run_backtest(payload: BacktestRequest, db: Session = Depends(get_db)) -> dict:
    try:
        return backtest_to_schema(run_backtest(db, payload))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/backtests", response_model=list[BacktestRead])
def api_list_backtests(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(BacktestRun).order_by(BacktestRun.created_at.desc())).all()
    return [backtest_to_schema(row) for row in rows]


@app.get("/api/leaderboard")
def api_leaderboard(db: Session = Depends(get_db)) -> list[dict]:
    return rank_strategies(db)


@app.post("/api/portfolios")
def api_create_portfolio(payload: PortfolioCreate, db: Session = Depends(get_db)) -> dict:
    row = create_paper_portfolio(db, payload)
    return get_portfolio_state(db, row.id)


@app.get("/api/portfolios")
def api_list_portfolios(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(PaperPortfolio).order_by(PaperPortfolio.created_at.desc())).all()
    return [get_portfolio_state(db, row.id) for row in rows]


@app.get("/api/portfolios/{portfolio_id}")
def api_get_portfolio(portfolio_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        return get_portfolio_state(db, portfolio_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/portfolios/{portfolio_id}/orders")
def api_simulate_orders(
    portfolio_id: int, payload: SimulateOrdersRequest, db: Session = Depends(get_db)
) -> dict:
    try:
        return simulate_orders(db, portfolio_id, payload.orders)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/agent/run", response_model=AgentRunResponse)
def api_run_agent(payload: AgentRunRequest, db: Session = Depends(get_db)) -> dict:
    return run_supervisor_task(db, payload)


@app.post("/api/chat/stream")
def api_stream_chat(payload: ChatStreamRequest) -> StreamingResponse:
    return StreamingResponse(stream_chat_turn(payload), media_type="text/event-stream")


@app.get("/api/chat/sessions/{session_id}", response_model=ChatSessionRead)
def api_get_chat_session(session_id: int, db: Session = Depends(get_db)) -> ChatSessionRead:
    try:
        return read_chat_session(db, session_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/chat/approvals/{approval_id}")
def api_resolve_chat_approval(
    approval_id: int, payload: ChatApprovalRequest, db: Session = Depends(get_db)
) -> dict:
    try:
        return resolve_chat_approval(db, approval_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
