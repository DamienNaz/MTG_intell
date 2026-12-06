"""Pure market analytics used by the API and by ETL validation.

Prices in MongoDB's ``current_prices`` collection are stored in euros, while
``price_history`` stores integer cents.  The functions in this module accept
plain records and return JSON-friendly Python objects, which keeps the
calculations easy to test without requiring MongoDB.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable

import pandas as pd


def _frame(records: Iterable[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(list(records))
    for column in ("low", "trend", "avg", "avg7", "avg30", "trend-foil", "low-foil"):
        if column in frame:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame


def _clean(value: Any) -> Any:
    if isinstance(value, (list, dict, tuple)):
        return value
    if pd.isna(value):
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return value


def _records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    return [{key: _clean(value) for key, value in row.items()} for row in frame.to_dict("records")]


def overview(products: Iterable[dict[str, Any]], prices: Iterable[dict[str, Any]], last_update: Any = None) -> dict[str, Any]:
    """Return catalogue KPIs, collection/rareness summaries and top cards."""
    cards = _frame(products).merge(_frame(prices), on="idProduct", how="left", suffixes=("", "_price"))
    trend = "trend_price" if "trend_price" in cards else "trend"
    if trend not in cards:
        cards[trend] = pd.NA

    top = cards.dropna(subset=[trend]).nlargest(10, trend)
    expensive = top[[c for c in ("idProduct", "cardmarket_name", "name", "set_name", trend) if c in top]]

    by_set = cards.groupby("set_name", dropna=True).agg(
        total_cards=("idProduct", "count"), average_price=(trend, "mean")
    ).reset_index().sort_values("average_price", ascending=False)
    by_rarity = cards.groupby("rarity", dropna=True).agg(
        total_cards=("idProduct", "count"), average_price=(trend, "mean")
    ).reset_index()

    return {
        "total_cards": int(cards["idProduct"].nunique()) if "idProduct" in cards else 0,
        "total_sets": int(cards["set_name"].nunique()) if "set_name" in cards else 0,
        "average_price": _clean(cards[trend].mean()),
        "last_update": _clean(last_update),
        "by_collection": _records(by_set.head(100)),
        "by_rarity": _records(by_rarity),
        "top_10_expensive": _records(expensive),
    }


def history_analytics(records: Iterable[dict[str, Any]], product_id: int | None = None) -> dict[str, Any]:
    """Calculate trend, volatility, moving averages, RSI and 90-day extremes."""
    frame = pd.DataFrame(list(records))
    if frame.empty:
        return {"days": 0, "trend": None, "volatility": None, "moving_averages": {}, "rsi": None, "high_90d": None, "low_90d": None}
    if product_id is not None and "p" in frame:
        frame = frame[frame["p"] == product_id]
    frame["date"] = pd.to_datetime(frame["d"])
    frame["price"] = pd.to_numeric(frame.get("t"), errors="coerce") / 100
    series = frame.dropna(subset=["price"]).sort_values("date")["price"]
    if series.empty:
        return {"days": 0, "trend": None, "volatility": None, "moving_averages": {}, "rsi": None, "high_90d": None, "low_90d": None}
    delta = series.diff().dropna()
    gains = delta.clip(lower=0).rolling(14).mean()
    losses = -delta.clip(upper=0).rolling(14).mean()
    rs = gains / losses.replace(0, pd.NA)
    rsi = (100 - (100 / (1 + rs))).dropna()
    return {
        "days": int(series.size),
        "trend": _clean((series.iloc[-1] - series.iloc[0]) / series.iloc[0] * 100) if series.iloc[0] else None,
        "volatility": _clean(series.pct_change().std() * 100),
        "moving_averages": {str(days): _clean(series.tail(days).mean()) for days in (7, 14, 30) if len(series) >= days},
        "rsi": _clean(rsi.iloc[-1]) if not rsi.empty else None,
        "high_90d": _clean(series.max()),
        "low_90d": _clean(series.min()),
    }


def opportunities(records: Iterable[dict[str, Any]], budget: float | None = None) -> list[dict[str, Any]]:
    """Rank cards whose low price is below trend and the 30-day average."""
    cards = _frame(records)
    required = {"idProduct", "low", "trend", "avg30"}
    if cards.empty or not required.issubset(cards.columns):
        return []
    cards = cards[(cards["low"] > 0) & (cards["trend"] > 0) & (cards["avg30"] > 0)]
    if budget is not None:
        cards = cards[cards["low"] <= budget]
    cards = cards.copy()
    cards["discount_pct"] = (1 - cards["low"] / cards["trend"]) * 100
    cards["roi_pct"] = (cards["trend"] / cards["low"] - 1) * 100
    cards = cards[(cards["discount_pct"] > 0) & (cards["low"] < cards["avg30"])]
    return _records(cards.sort_values(["roi_pct", "discount_pct"], ascending=False).head(100))
