from datetime import date

import numpy as np
import pandas as pd
import yfinance as yf
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PriceBar

DEFAULT_UNIVERSE = ["AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "JPM", "UNH", "XOM", "SPY"]


def normalize_symbols(symbols: list[str]) -> list[str]:
    return sorted({symbol.strip().upper() for symbol in symbols if symbol.strip()})


def screen_universe(filters: dict | None = None) -> list[str]:
    filters = filters or {}
    limit = int(filters.get("limit", len(DEFAULT_UNIVERSE)))
    query = str(filters.get("query", "")).upper().strip()
    symbols = DEFAULT_UNIVERSE
    if query:
        symbols = [symbol for symbol in symbols if query in symbol]
    return symbols[: max(1, min(limit, len(DEFAULT_UNIVERSE)))]


def _synthetic_prices(symbol: str, start: str, end: str) -> pd.DataFrame:
    dates = pd.date_range(start=start, end=end, freq="B")
    seed = sum(ord(ch) for ch in symbol)
    rng = np.random.default_rng(seed)
    returns = rng.normal(0.0004, 0.018, len(dates))
    close = 100 * (1 + pd.Series(returns, index=dates)).cumprod()
    open_ = close.shift(1).fillna(close.iloc[0]) * (1 + rng.normal(0, 0.003, len(dates)))
    high = np.maximum(open_, close) * (1 + rng.uniform(0.001, 0.02, len(dates)))
    low = np.minimum(open_, close) * (1 - rng.uniform(0.001, 0.02, len(dates)))
    return pd.DataFrame(
        {
            "symbol": symbol,
            "date": dates.strftime("%Y-%m-%d"),
            "open": open_.to_numpy(),
            "high": high.to_numpy(),
            "low": low.to_numpy(),
            "close": close.to_numpy(),
            "volume": rng.integers(1_000_000, 12_000_000, len(dates)),
        }
    )


def _download_symbol(symbol: str, start: str, end: str) -> pd.DataFrame:
    try:
        data = yf.download(symbol, start=start, end=end, interval="1d", progress=False, auto_adjust=True)
    except Exception:
        data = pd.DataFrame()
    if data.empty:
        return _synthetic_prices(symbol, start, end)
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)
    data = data.reset_index()
    return pd.DataFrame(
        {
            "symbol": symbol,
            "date": pd.to_datetime(data["Date"]).dt.strftime("%Y-%m-%d"),
            "open": data["Open"].astype(float),
            "high": data["High"].astype(float),
            "low": data["Low"].astype(float),
            "close": data["Close"].astype(float),
            "volume": data["Volume"].fillna(0).astype(float),
        }
    )


def fetch_price_data(db: Session, symbols: list[str], start: str, end: str) -> pd.DataFrame:
    symbols = normalize_symbols(symbols)
    frames: list[pd.DataFrame] = []
    for symbol in symbols:
        existing = db.scalars(
            select(PriceBar)
            .where(PriceBar.symbol == symbol, PriceBar.date >= start, PriceBar.date <= end)
            .order_by(PriceBar.date.asc())
        ).all()
        if existing:
            frames.append(
                pd.DataFrame(
                    [
                        {
                            "symbol": row.symbol,
                            "date": row.date,
                            "open": row.open,
                            "high": row.high,
                            "low": row.low,
                            "close": row.close,
                            "volume": row.volume,
                        }
                        for row in existing
                    ]
                )
            )
            continue
        downloaded = _download_symbol(symbol, start, end)
        for row in downloaded.to_dict(orient="records"):
            db.merge(PriceBar(**row))
        db.commit()
        frames.append(downloaded)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True).sort_values(["symbol", "date"])


def latest_close(db: Session, symbol: str) -> float:
    today = date.today().isoformat()
    data = fetch_price_data(db, [symbol], "2024-01-01", today)
    symbol_data = data[data["symbol"] == symbol.upper()].sort_values("date")
    if symbol_data.empty:
        return 100.0
    return float(symbol_data.iloc[-1]["close"])

