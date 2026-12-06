"""Regression tests for the market analytics requested by the dashboard."""

from backend.etl.analytics import history_analytics, opportunities, overview


def test_overview_has_collection_rarity_and_top_cards():
    products = [
        {"idProduct": 1, "cardmarket_name": "Alpha", "set_name": "Set A", "rarity": "rare"},
        {"idProduct": 2, "cardmarket_name": "Beta", "set_name": "Set A", "rarity": "common"},
        {"idProduct": 3, "cardmarket_name": "Gamma", "set_name": "Set B", "rarity": "mythic"},
    ]
    prices = [{"idProduct": 1, "trend": 20}, {"idProduct": 2, "trend": 2}, {"idProduct": 3, "trend": 50}]

    result = overview(products, prices, "2026-12-06")

    assert result["total_cards"] == 3
    assert result["average_price"] == 24
    assert result["top_10_expensive"][0]["idProduct"] == 3
    assert {item["set_name"] for item in result["by_collection"]} == {"Set A", "Set B"}


def test_history_analytics_calculates_change_extremes_and_averages():
    records = [
        {"p": 1, "d": "2026-12-01", "t": 1000},
        {"p": 1, "d": "2026-12-02", "t": 1200},
        {"p": 1, "d": "2026-12-03", "t": 1500},
    ]

    result = history_analytics(records, 1)

    assert result["days"] == 3
    assert result["trend"] == 50
    assert result["low_90d"] == 10
    assert result["high_90d"] == 15
    assert result["moving_averages"] == {}


def test_opportunities_ranks_discounted_cards_and_applies_budget():
    records = [
        {"idProduct": 1, "cardmarket_name": "Good", "low": 5, "trend": 10, "avg30": 9},
        {"idProduct": 2, "cardmarket_name": "Over budget", "low": 20, "trend": 30, "avg30": 25},
        {"idProduct": 3, "cardmarket_name": "No discount", "low": 10, "trend": 10, "avg30": 9},
    ]

    result = opportunities(records, budget=10)

    assert [item["idProduct"] for item in result] == [1]
    assert result[0]["discount_pct"] == 50
    assert result[0]["roi_pct"] == 100
