import json
from collections.abc import Iterator
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models import ChatApproval, ChatMessage, ChatSession, PaperPortfolio
from app.schemas import (
    BacktestRequest,
    ChatApprovalRequest,
    ChatEvent,
    ChatSessionRead,
    ChatStreamRequest,
    ChatWidget,
    OrderRequest,
    PortfolioCreate,
    StrategyCreate,
)
from app.services.audit import get_audit_trail, log_event
from app.services.backtest import backtest_to_schema, rank_strategies, run_backtest
from app.services.portfolio import (
    create_paper_portfolio,
    get_portfolio_state,
    propose_rebalance,
    simulate_orders,
)
from app.services.strategy import create_strategy, default_strategy_from_prompt, strategy_to_schema


def _build_live_supervisor():
    from app.agents.supervisor import _build_supervisor

    return _build_supervisor()


def _sse(event: ChatEvent) -> str:
    return f"event: {event.type}\ndata: {event.model_dump_json()}\n\n"


def _emit(event_type: str, data: dict | None = None) -> str:
    return _sse(ChatEvent(type=event_type, data=data or {}))


def _session_title(message: str) -> str:
    title = " ".join(message.strip().split())
    if len(title) <= 70:
        return title or "New chat"
    return f"{title[:67]}..."


def _message_to_schema(row: ChatMessage) -> dict:
    return {
        "id": row.id,
        "role": row.role,
        "text": row.text,
        "parts": json.loads(row.parts_json or "[]"),
        "created_at": row.created_at.isoformat(),
    }


def _session_to_schema(row: ChatSession) -> dict:
    messages = sorted(row.messages, key=lambda item: item.created_at)
    return {
        "id": row.id,
        "title": row.title,
        "messages": [_message_to_schema(message) for message in messages],
    }


def read_chat_session(db: Session, session_id: int) -> ChatSessionRead:
    row = db.get(ChatSession, session_id)
    if not row:
        raise ValueError("Chat session not found.")
    return ChatSessionRead.model_validate(_session_to_schema(row))


def _get_or_create_session(db: Session, request: ChatStreamRequest) -> ChatSession:
    if request.session_id:
        row = db.get(ChatSession, request.session_id)
        if row:
            return row
    row = ChatSession(title=_session_title(request.message))
    db.add(row)
    db.commit()
    db.refresh(row)
    log_event(db, "chat_session", row.id, "chat_session_created", {"title": row.title})
    return row


def _add_message(db: Session, session: ChatSession, role: str, text: str, parts: list[dict] | None = None) -> None:
    session.updated_at = datetime.utcnow()
    db.add(
        ChatMessage(
            session_id=session.id,
            role=role,
            text=text,
            parts_json=json.dumps(parts or [], default=str),
        )
    )
    db.commit()


def _widget(widget_type: str, title: str, data: dict) -> dict:
    return ChatWidget(type=widget_type, title=title, data=data).model_dump()


def _get_or_create_portfolio(db: Session, portfolio_id: int | None) -> dict:
    if portfolio_id:
        return get_portfolio_state(db, portfolio_id)
    existing = db.scalars(select(PaperPortfolio).order_by(PaperPortfolio.created_at.desc())).first()
    if existing:
        return get_portfolio_state(db, existing.id)
    created = create_paper_portfolio(db, PortfolioCreate())
    return get_portfolio_state(db, created.id)


def _create_research_run(db: Session, request: ChatStreamRequest) -> tuple[dict, dict]:
    spec = default_strategy_from_prompt(request.message)
    strategy = create_strategy(
        db,
        StrategyCreate(
            spec=spec,
            rationale="Created from the chat-first deterministic research workflow.",
        ),
    )
    backtest = run_backtest(
        db,
        BacktestRequest(
            strategy_id=strategy.id,
            universe=spec.universe,
            start=request.date_range.start,
            end=request.date_range.end,
        ),
    )
    return strategy_to_schema(strategy), backtest_to_schema(backtest)


def _summary_for_backtest(strategy: dict, backtest: dict) -> str:
    metrics = backtest["metrics"]
    return (
        f"I created and backtested {strategy['name']}. "
        f"Sharpe is {metrics.get('sharpe', 0):.2f}, "
        f"CAGR is {metrics.get('cagr', 0):.2%}, and max drawdown is "
        f"{metrics.get('max_drawdown', 0):.2%}. This is paper-trading research, "
        "not financial advice."
    )


def _wants_order_proposal(message: str) -> bool:
    text = message.lower()
    return any(term in text for term in ["rebalance", "order", "trade", "buy ", "sell "])


def _wants_portfolio(message: str) -> bool:
    text = message.lower()
    return "portfolio" in text and any(term in text for term in ["create", "new", "start", "show"])


def _stream_fallback_turn(db: Session, request: ChatStreamRequest, session: ChatSession) -> Iterator[str]:
    widgets: list[dict] = []
    assistant_text = ""

    yield _emit("progress", {"message": "Interpreting your request"})

    if _wants_portfolio(request.message) and not _wants_order_proposal(request.message):
        portfolio = _get_or_create_portfolio(db, request.portfolio_id)
        widget = _widget("portfolio_snapshot", "Paper Portfolio", {"portfolio": portfolio})
        widgets.append(widget)
        assistant_text = (
            f"Here is {portfolio['name']}: equity ${portfolio['equity']:,.2f}, "
            f"cash ${portfolio['cash']:,.2f}, and {len(portfolio['positions'])} open positions."
        )
        yield _emit("widget", {"widget": widget})
        yield _emit("text_delta", {"text": assistant_text})
        _add_message(db, session, "assistant", assistant_text, [{"type": "widget", "widget": widget}])
        return

    yield _emit("progress", {"message": "Generating and validating a strategy"})
    strategy, backtest = _create_research_run(db, request)
    strategy_widget = _widget("strategy_summary", strategy["name"], {"strategy": strategy})
    backtest_widget = _widget("backtest_result", "Backtest Result", {"backtest": backtest})
    curve_widget = _widget("equity_curve", "Equity Curve", {"backtest": backtest})
    leaderboard_widget = _widget("leaderboard", "Strategy Leaderboard", {"rows": rank_strategies(db)})
    widgets.extend([strategy_widget, backtest_widget, curve_widget, leaderboard_widget])

    yield _emit("progress", {"message": "Running deterministic backtest"})
    for widget in widgets:
        yield _emit("widget", {"widget": widget})

    if _wants_order_proposal(request.message):
        yield _emit("progress", {"message": "Preparing paper-trade proposal for approval"})
        portfolio = _get_or_create_portfolio(db, request.portfolio_id)
        orders = propose_rebalance(db, portfolio["id"], strategy["id"])
        approval = ChatApproval(
            session_id=session.id,
            action="simulate_orders",
            payload_json=json.dumps({"portfolio_id": portfolio["id"], "orders": orders}, default=str),
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)
        order_widget = _widget(
            "order_proposal",
            "Paper Order Approval",
            {"approval_id": approval.id, "portfolio": portfolio, "orders": orders},
        )
        widgets.append(order_widget)
        yield _emit("widget", {"widget": order_widget})
        yield _emit(
            "action_required",
            {
                "approval_id": approval.id,
                "action": "simulate_orders",
                "summary": "Approve to simulate these paper orders.",
            },
        )
        log_event(
            db,
            "chat_session",
            session.id,
            "approval_requested",
            {"approval_id": approval.id, "action": "simulate_orders"},
        )
        assistant_text = (
            f"I created {strategy['name']} and prepared a paper rebalance proposal. "
            "I will not simulate the orders unless you approve them."
        )
    else:
        assistant_text = _summary_for_backtest(strategy, backtest)

    yield _emit("text_delta", {"text": assistant_text})
    parts = [{"type": "widget", "widget": widget} for widget in widgets]
    _add_message(db, session, "assistant", assistant_text, parts)


def _stream_live_turn(db: Session, request: ChatStreamRequest, session: ChatSession) -> Iterator[str] | None:
    app = _build_live_supervisor()
    if app is None:
        return None

    def events() -> Iterator[str]:
        yield _emit("progress", {"message": "Delegating to the live supervisor"})
        result = app.invoke({"messages": [{"role": "user", "content": request.message}]})
        content = result["messages"][-1].content
        text = str(content)
        yield _emit("text_delta", {"text": text})

        leaderboard = rank_strategies(db)
        parts: list[dict] = []
        if leaderboard:
            widget = _widget("leaderboard", "Strategy Leaderboard", {"rows": leaderboard})
            parts.append({"type": "widget", "widget": widget})
            yield _emit("widget", {"widget": widget})
        _add_message(db, session, "assistant", text, parts)

    return events()


def stream_chat_turn(request: ChatStreamRequest) -> Iterator[str]:
    with SessionLocal() as db:
        session = _get_or_create_session(db, request)
        _add_message(db, session, "user", request.message)
        yield _emit("session", {"session": {"id": session.id, "title": session.title}})
        try:
            live_events = _stream_live_turn(db, request, session)
            if live_events is None:
                yield from _stream_fallback_turn(db, request, session)
            else:
                yield from live_events
            yield _emit("done", {"session_id": session.id})
        except Exception as exc:
            text = f"Something went wrong while handling that chat turn: {exc}"
            _add_message(db, session, "assistant", text, [{"type": "error", "message": text}])
            yield _emit("error", {"message": str(exc)})
            yield _emit("done", {"session_id": session.id})


def resolve_chat_approval(db: Session, approval_id: int, request: ChatApprovalRequest) -> dict:
    approval = db.get(ChatApproval, approval_id)
    if not approval:
        raise ValueError("Approval not found.")
    if approval.status != "pending":
        return {
            "approval_id": approval.id,
            "status": approval.status,
            "result": json.loads(approval.result_json or "{}"),
        }

    payload = json.loads(approval.payload_json or "{}")
    if not request.approved:
        approval.status = "rejected"
        approval.result_json = json.dumps({"message": "Action rejected by user."})
        approval.resolved_at = datetime.utcnow()
        db.commit()
        log_event(
            db,
            "chat_session",
            approval.session_id,
            "approval_rejected",
            {"approval_id": approval.id, "action": approval.action},
        )
        return {"approval_id": approval.id, "status": approval.status, "result": json.loads(approval.result_json)}

    if approval.action != "simulate_orders":
        raise ValueError("Unsupported approval action.")

    portfolio = simulate_orders(
        db,
        int(payload["portfolio_id"]),
        [OrderRequest.model_validate(order) for order in payload.get("orders", [])],
    )
    audit = get_audit_trail(db, "portfolio", int(payload["portfolio_id"]))
    result = {"portfolio": portfolio, "audit": audit}
    approval.status = "approved"
    approval.result_json = json.dumps(result, default=str)
    approval.resolved_at = datetime.utcnow()
    db.commit()
    log_event(
        db,
        "chat_session",
        approval.session_id,
        "approval_approved",
        {"approval_id": approval.id, "action": approval.action},
    )
    return {"approval_id": approval.id, "status": approval.status, "result": result}
