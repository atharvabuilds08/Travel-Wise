"""Unit tests for TravelWise core data prep, budget, hotel, sentiment, and forecast engines."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from src.budget import compare_destination_budgets, estimate_trip_budget
from src.data_prep import convert_currency, load_and_clean_data
from src.forecasting import run_demand_forecast, simulate_revenue_scenarios
from src.hotels import compute_value_scores, filter_hotels
from src.sentiment import analyze_reviews, score_reviews_vader

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def clean_data():
    """Load and clean the bundled sample datasets once per test module."""
    return load_and_clean_data(DATA_DIR)


def test_data_loading_and_cleaning(clean_data):
    """Verify cleaning pipeline resolves missing values and covers all 8 destinations."""
    assert len(clean_data.destinations) >= 8
    assert len(clean_data.quality_report) == 5
    for report in clean_data.quality_report:
        assert report["clean_rows"] > 0
        assert report["missing_after"] == 0


def test_currency_conversion():
    """Verify INR/USD conversion helper."""
    assert convert_currency(8400.0, "INR") == pytest.approx(8400.0)
    assert convert_currency(8400.0, "USD") == pytest.approx(100.0)


def test_budget_calculation_and_seasonality(clean_data):
    """Verify itemized budget math, room scaling, and style ordering."""
    mid = estimate_trip_budget(
        costs_df=clean_data.costs,
        seasonality_df=clean_data.seasonality,
        destination="Goa",
        start_date=date(2026, 12, 15),  # Peak season in Goa
        end_date=date(2026, 12, 20),
        travelers=3,  # Should require 2 double-occupancy rooms
        trip_style="Mid-range",
    )
    lux = estimate_trip_budget(
        costs_df=clean_data.costs,
        seasonality_df=clean_data.seasonality,
        destination="Goa",
        start_date=date(2026, 12, 15),
        end_date=date(2026, 12, 20),
        travelers=3,
        trip_style="Luxury",
    )
    offpeak = estimate_trip_budget(
        costs_df=clean_data.costs,
        seasonality_df=clean_data.seasonality,
        destination="Goa",
        start_date=date(2026, 7, 10),  # Monsoon off-peak in Goa
        end_date=date(2026, 7, 15),
        travelers=3,
        trip_style="Mid-range",
    )

    assert mid.nights == 5
    assert mid.rooms == 2
    assert mid.season_type == "Peak"
    assert offpeak.season_type == "Off-Peak"
    assert mid.season_multiplier > offpeak.season_multiplier
    assert mid.total_inr == pytest.approx(
        mid.transport_inr + mid.accommodation_inr + mid.food_inr + mid.activities_inr,
        rel=1e-4,
    )
    assert mid.low_inr < mid.expected_inr < mid.high_inr
    assert lux.total_inr > mid.total_inr > offpeak.total_inr

    comp = compare_destination_budgets(
        clean_data.costs,
        clean_data.seasonality,
        date(2026, 12, 15),
        date(2026, 12, 20),
        travelers=2,
        trip_style="Budget",
    )
    assert len(comp) == len(clean_data.destinations)


def test_hotel_filtering_and_value_score(clean_data):
    """Verify hotel Value Score bounds, weight normalization, and empty-filter safety."""
    goa_hotels = filter_hotels(clean_data.hotels, destination="Goa")
    assert not goa_hotels.empty

    scored = compute_value_scores(goa_hotels)
    assert scored["value_score"].between(0.0, 100.0).all()
    assert scored["value_score"].is_monotonic_decreasing

    # Zero-weight edge case must fall back safely without NaN/ZeroDivisionError
    zero_w = compute_value_scores(
        goa_hotels,
        weights={"rating": 0, "price": 0, "distance": 0, "reviews": 0, "facilities": 0},
    )
    assert zero_w["value_score"].notna().all()

    # Empty filter combination must return an empty DataFrame cleanly
    empty_filtered = filter_hotels(
        clean_data.hotels,
        destination="Goa",
        min_rating=4.99,
        max_price_inr=100.0,
    )
    empty_scored = compute_value_scores(empty_filtered)
    assert empty_scored.empty


def test_sentiment_scoring_and_topics(clean_data):
    """Verify VADER scoring and topic frequency extraction."""
    scored = score_reviews_vader(clean_data.reviews)
    summary = analyze_reviews(scored, destination="Goa")
    assert not summary.scored_df.empty
    assert 0.0 <= summary.sentiment_index_100 <= 100.0
    assert summary.positive_pct + summary.neutral_pct + summary.negative_pct == pytest.approx(
        100.0, abs=0.3
    )
    assert not summary.topic_frequencies.empty


def test_demand_forecast_and_revenue_scenarios(clean_data):
    """Verify seasonal demand forecast, backtest metrics, and scenario comparison."""
    fc = run_demand_forecast(
        clean_data.revenue,
        destination="Goa",
        target_col="demand_rooms",
        horizon_months=12,
        prefer_model="Holt-Winters",
    )
    assert len(fc.forecast_df) == 12
    assert len(fc.backtest_df) >= 3
    assert fc.mae >= 0.0
    assert fc.rmse >= fc.mae * 0.99
    assert 0.0 <= fc.mape < 100.0
    assert (fc.forecast_df["lower_95"] <= fc.forecast_df["forecast"]).all()
    assert (fc.forecast_df["forecast"] <= fc.forecast_df["upper_95"]).all()

    scen_df, sens_df = simulate_revenue_scenarios(
        clean_data.revenue,
        destination="Goa",
        season="Peak",
        price_change_pct=10.0,
        elasticity=-0.6,
        occupancy_cap=0.90,
    )
    assert len(scen_df) == 3
    assert set(scen_df["Scenario"]) == {"Pessimistic", "Base (Your Inputs)", "Optimistic"}
    pess = scen_df.loc[scen_df["Scenario"] == "Pessimistic", "Estimated Monthly Revenue (INR)"].iloc[0]
    opt = scen_df.loc[scen_df["Scenario"] == "Optimistic", "Estimated Monthly Revenue (INR)"].iloc[0]
    assert opt > pess
    assert not sens_df.empty
