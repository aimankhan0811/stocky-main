import json
from math import sqrt

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BacktestRun, Strategy
from app.schemas import BacktestRequest, StrategySpec
from app.services.audit import log_event
from app.services.market_data import fetch_price_data


def _rsi(close: pd.Series, window: int) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(window).mean()
    loss = -delta.clip(upper=0).rolling(window).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _signals(close: pd.Series, spec: StrategySpec) -> pd.Series:
    params = spec.parameters
    if spec.kind == "sma_cross":
        fast = close.rolling(int(params["fast_window"])).mean()
        slow = close.rolling(int(params["slow_window"])).mean()
        return (fast > slow).astype(float)
    if spec.kind == "rsi_reversion":
        rsi = _rsi(close, int(params["rsi_window"]))
        long = pd.Series(False, index=close.index)
        in_trade = False
        for idx, value in rsi.items():
            if not in_trade and value < float(params["entry_rsi"]):
                in_trade = True
            elif in_trade and value > float(params["exit_rsi"]):
                in_trade = False
            long.loc[idx] = in_trade
        return long.astype(float)
    lookback = int(params["lookback_window"])
    prior_high = close.shift(1).rolling(lookback).max()
    return (close > prior_high).astype(float)


def _metrics(equity: pd.Series, exposure: pd.Series, trades: list[dict]) -> dict[str, float]:
    returns = equity.pct_change().fillna(0)
    total_return = float(equity.iloc[-1] / equity.iloc[0] - 1) if len(equity) > 1 else 0.0
    years = max(len(equity) / 252, 1 / 252)
    cagr = float((1 + total_return) ** (1 / years) - 1)
    vol = float(returns.std() * sqrt(252))
    sharpe = float((returns.mean() * 252) / vol) if vol else 0.0
    downside = returns[returns < 0].std() * sqrt(252)
    sortino = float((returns.mean() * 252) / downside) if downside else 0.0
    peak = equity.cummax()
    drawdown = equity / peak - 1
    wins = [trade for trade in trades if trade.get("pnl", 0) > 0]
    return {
        "total_return": total_return,
        "cagr": cagr,
        "sharpe": sharpe,
        "sortino": sortino,
        "max_drawdown": float(drawdown.min()),
        "win_rate": float(len(wins) / len(trades)) if trades else 0.0,
        "turnover": float(len(trades) / max(len(equity), 1)),
        "exposure": float(exposure.mean()) if len(exposure) else 0.0,
        "average_holding_period": float(np.mean([t["holding_days"] for t in trades])) if trades else 0.0,
    }


def run_backtest(db: Session, request: BacktestRequest) -> BacktestRun:
    if request.strategy_id:
        strategy = db.get(Strategy, request.strategy_id)
        if not strategy:
            raise ValueError("Strategy not found.")
        spec = StrategySpec.model_validate_json(strategy.spec_json)
    elif request.strategy_spec:
        strategy = Strategy(name=request.strategy_spec.name, spec_json=request.strategy_spec.model_dump_json())
        db.add(strategy)
        db.commit()
        db.refresh(strategy)
        spec = request.strategy_spec
    else:
        raise ValueError("strategy_id or strategy_spec is required.")

    universe = request.universe or spec.universe
    prices = fetch_price_data(db, universe, request.start, request.end)
    if prices.empty:
        raise ValueError("No price data available.")

    equity = pd.Series(dtype=float)
    exposure = pd.Series(dtype=float)
    trades: list[dict] = []
    symbol_returns = []
    for symbol, frame in prices.groupby("symbol"):
        frame = frame.sort_values("date").set_index("date")
        close = frame["close"].astype(float)
        signal = _signals(close, spec).shift(1).fillna(0)
        daily_return = close.pct_change().fillna(0) * signal
        costs = signal.diff().abs().fillna(0) * ((request.slippage_bps + request.commission_bps) / 10000)
        symbol_returns.append((daily_return - costs).rename(symbol))

        changes = signal.diff().fillna(signal)
        entries = list(changes[changes > 0].index)
        exits = list(changes[changes < 0].index)
        for entry, exit_ in zip(entries, exits):
            entry_price = close.loc[entry]
            exit_price = close.loc[exit_]
            holding_days = max(1, close.loc[entry:exit_].shape[0])
            trades.append(
                {
                    "symbol": symbol,
                    "entry_date": entry,
                    "exit_date": exit_,
                    "entry_price": float(entry_price),
                    "exit_price": float(exit_price),
                    "pnl": float(exit_price / entry_price - 1),
                    "holding_days": holding_days,
                }
            )

    returns_df = pd.concat(symbol_returns, axis=1).fillna(0)
    portfolio_returns = returns_df.mean(axis=1)
    equity = (1 + portfolio_returns).cumprod() * 100000
    exposure = (returns_df != 0).mean(axis=1)
    metrics = _metrics(equity, exposure, trades)
    curve = [{"date": idx, "equity": float(value)} for idx, value in equity.items()]

    row = BacktestRun(
        strategy_id=strategy.id,
        universe=json.dumps(universe),
        start_date=request.start,
        end_date=request.end,
        metrics_json=json.dumps(metrics),
        equity_curve_json=json.dumps(curve),
        trades_json=json.dumps(trades),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_event(db, "backtest", row.id, "backtest_completed", {"strategy_id": strategy.id})
    return row


def backtest_to_schema(row: BacktestRun) -> dict:
    return {
        "id": row.id,
        "strategy_id": row.strategy_id,
        "universe": json.loads(row.universe),
        "metrics": json.loads(row.metrics_json),
        "equity_curve": json.loads(row.equity_curve_json),
        "trades": json.loads(row.trades_json),
    }


def rank_strategies(db: Session, limit: int = 20) -> list[dict]:
    rows = db.scalars(select(BacktestRun).order_by(BacktestRun.created_at.desc())).all()
    ranked = []
    for row in rows:
        payload = backtest_to_schema(row)
        metrics = payload["metrics"]
        score = metrics.get("sharpe", 0) + metrics.get("cagr", 0) + metrics.get("max_drawdown", 0)
        payload["score"] = float(score)
        ranked.append(payload)
    return sorted(ranked, key=lambda item: item["score"], reverse=True)[:limit]

