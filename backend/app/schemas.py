from typing import Literal

from pydantic import BaseModel, Field, field_validator


StrategyKind = Literal["sma_cross", "rsi_reversion", "momentum_breakout"]


class RiskRules(BaseModel):
    max_position_pct: float = Field(default=0.1, gt=0, le=1)
    max_drawdown_pct: float = Field(default=0.2, gt=0, le=1)
    stop_loss_pct: float | None = Field(default=None, gt=0, le=1)


class StrategySpec(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    kind: StrategyKind
    thesis: str = Field(min_length=10, max_length=1200)
    universe: list[str] = Field(default_factory=lambda: ["AAPL", "MSFT", "NVDA", "SPY"])
    parameters: dict[str, float | int]
    entry_rule: str = Field(min_length=3, max_length=400)
    exit_rule: str = Field(min_length=3, max_length=400)
    risk: RiskRules = Field(default_factory=RiskRules)

    @field_validator("universe")
    @classmethod
    def normalize_universe(cls, value: list[str]) -> list[str]:
        symbols = sorted({symbol.strip().upper() for symbol in value if symbol.strip()})
        if not symbols:
            raise ValueError("Universe must contain at least one symbol.")
        if len(symbols) > 50:
            raise ValueError("Universe is capped at 50 symbols for local v1.")
        return symbols


class StrategyCreate(BaseModel):
    spec: StrategySpec
    rationale: str = ""


class StrategyRead(BaseModel):
    id: int
    name: str
    status: str
    spec: StrategySpec
    rationale: str


class DateRange(BaseModel):
    start: str = "2023-01-01"
    end: str = "2025-12-31"


class FetchPriceRequest(DateRange):
    symbols: list[str]
    interval: Literal["1d"] = "1d"


class BacktestRequest(DateRange):
    strategy_spec: StrategySpec | None = None
    strategy_id: int | None = None
    universe: list[str] | None = None
    slippage_bps: float = Field(default=5, ge=0, le=100)
    commission_bps: float = Field(default=1, ge=0, le=100)


class BacktestRead(BaseModel):
    id: int
    strategy_id: int
    universe: list[str]
    metrics: dict[str, float]
    equity_curve: list[dict]
    trades: list[dict]


class AgentRunRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=4000)
    portfolio_id: int | None = None
    date_range: DateRange = Field(default_factory=DateRange)


class AgentRunResponse(BaseModel):
    summary: str
    strategy: StrategyRead | None = None
    backtest: BacktestRead | None = None
    notes: list[str] = Field(default_factory=list)


class PortfolioCreate(BaseModel):
    name: str = Field(default="Main Paper Portfolio", min_length=3, max_length=120)
    initial_cash: float = Field(default=100000, gt=0)


class OrderRequest(BaseModel):
    symbol: str
    side: Literal["buy", "sell"]
    quantity: float = Field(gt=0)


class SimulateOrdersRequest(BaseModel):
    orders: list[OrderRequest]


ChatWidgetKind = Literal[
    "strategy_summary",
    "backtest_result",
    "equity_curve",
    "leaderboard",
    "portfolio_snapshot",
    "order_proposal",
    "audit_trail",
]

ChatEventKind = Literal[
    "session",
    "text_delta",
    "progress",
    "widget",
    "action_required",
    "error",
    "done",
]


class ChatWidget(BaseModel):
    type: ChatWidgetKind
    title: str
    data: dict


class ChatEvent(BaseModel):
    type: ChatEventKind
    data: dict = Field(default_factory=dict)


class ChatStreamRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: int | None = None
    portfolio_id: int | None = None
    date_range: DateRange = Field(default_factory=DateRange)


class ChatApprovalRequest(BaseModel):
    approved: bool


class ChatMessageRead(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    text: str
    parts: list[dict] = Field(default_factory=list)
    created_at: str


class ChatSessionRead(BaseModel):
    id: int
    title: str
    messages: list[ChatMessageRead] = Field(default_factory=list)
