from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PaperOrder, PaperPortfolio, Position
from app.schemas import OrderRequest, PortfolioCreate
from app.services.audit import log_event
from app.services.market_data import latest_close


def create_paper_portfolio(db: Session, payload: PortfolioCreate) -> PaperPortfolio:
    row = PaperPortfolio(name=payload.name, initial_cash=payload.initial_cash, cash=payload.initial_cash)
    db.add(row)
    db.commit()
    db.refresh(row)
    log_event(db, "portfolio", row.id, "portfolio_created", {"initial_cash": row.initial_cash})
    return row


def get_or_create_position(db: Session, portfolio_id: int, symbol: str) -> Position:
    row = db.scalar(
        select(Position).where(Position.portfolio_id == portfolio_id, Position.symbol == symbol.upper())
    )
    if row:
        return row
    row = Position(portfolio_id=portfolio_id, symbol=symbol.upper())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def simulate_orders(db: Session, portfolio_id: int, orders: list[OrderRequest]) -> dict:
    portfolio = db.get(PaperPortfolio, portfolio_id)
    if not portfolio:
        raise ValueError("Portfolio not found.")
    filled = []
    for order in orders:
        symbol = order.symbol.upper()
        price = latest_close(db, symbol)
        notional = price * order.quantity
        position = get_or_create_position(db, portfolio.id, symbol)
        if order.side == "buy":
            if portfolio.cash < notional:
                raise ValueError(f"Insufficient cash for {symbol}.")
            new_quantity = position.quantity + order.quantity
            position.average_price = (
                ((position.quantity * position.average_price) + notional) / new_quantity
                if new_quantity
                else price
            )
            position.quantity = new_quantity
            portfolio.cash -= notional
        else:
            if position.quantity < order.quantity:
                raise ValueError(f"Insufficient position for {symbol}.")
            position.quantity -= order.quantity
            portfolio.cash += notional
        paper_order = PaperOrder(
            portfolio_id=portfolio.id,
            symbol=symbol,
            side=order.side,
            quantity=order.quantity,
            fill_price=price,
        )
        db.add(paper_order)
        filled.append({"symbol": symbol, "side": order.side, "quantity": order.quantity, "fill_price": price})
    db.commit()
    log_event(db, "portfolio", portfolio.id, "orders_simulated", {"orders": filled})
    return get_portfolio_state(db, portfolio.id)


def get_portfolio_state(db: Session, portfolio_id: int) -> dict:
    portfolio = db.get(PaperPortfolio, portfolio_id)
    if not portfolio:
        raise ValueError("Portfolio not found.")
    positions = []
    position_value = 0.0
    for position in portfolio.positions:
        price = latest_close(db, position.symbol)
        market_value = position.quantity * price
        position_value += market_value
        positions.append(
            {
                "symbol": position.symbol,
                "quantity": position.quantity,
                "average_price": position.average_price,
                "last_price": price,
                "market_value": market_value,
                "unrealized_pnl": market_value - position.quantity * position.average_price,
            }
        )
    return {
        "id": portfolio.id,
        "name": portfolio.name,
        "cash": portfolio.cash,
        "initial_cash": portfolio.initial_cash,
        "equity": portfolio.cash + position_value,
        "positions": positions,
        "orders": [
            {
                "id": order.id,
                "symbol": order.symbol,
                "side": order.side,
                "quantity": order.quantity,
                "fill_price": order.fill_price,
                "created_at": order.created_at.isoformat(),
            }
            for order in sorted(portfolio.orders, key=lambda item: item.created_at, reverse=True)
        ],
    }


def propose_rebalance(db: Session, portfolio_id: int, strategy_id: int) -> list[dict]:
    portfolio = db.get(PaperPortfolio, portfolio_id)
    if not portfolio:
        raise ValueError("Portfolio not found.")
    # Conservative v1: propose a small SPY allocation until strategy-specific signals are added.
    price = latest_close(db, "SPY")
    target_notional = min(portfolio.cash * 0.1, portfolio.initial_cash * 0.05)
    quantity = max(0, int(target_notional // price))
    if quantity == 0:
        return []
    return [{"symbol": "SPY", "side": "buy", "quantity": quantity, "strategy_id": strategy_id}]

