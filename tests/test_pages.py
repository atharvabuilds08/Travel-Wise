"""End-to-end Streamlit AppTest smoke & interaction tests for all 7 pages."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
ALL_PAGES = [str(ROOT / "app.py")] + sorted(
    str(p) for p in (ROOT / "pages").glob("*.py")
)


@pytest.mark.parametrize("page_path", ALL_PAGES)
def test_page_renders_without_errors(page_path: str):
    """Every page must render cleanly with zero uncaught Streamlit exceptions."""
    at = AppTest.from_file(page_path, default_timeout=30)
    at.run()
    assert not at.exception, f"Exception on {page_path}: {at.exception}"


def test_sidebar_currency_and_destination_flow():
    """Verify switching destination and currency updates pages and persists across switch_page."""
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    at.run()
    assert not at.exception

    # Switch destination to Dubai and currency to USD in sidebar
    at.sidebar.selectbox[0].select("Dubai").run()
    at.sidebar.radio[1].set_value("USD").run()
    assert not at.exception
    assert at.session_state["tw_destination"] == "Dubai"
    assert at.session_state["tw_currency"] == "USD"

    # Switch to Budget Planner page and confirm state persists
    at.switch_page("pages/3_💰_Trip_Budget_Planner.py").run()
    assert not at.exception
    assert at.session_state["tw_destination"] == "Dubai"
    assert at.session_state["tw_currency"] == "USD"


def test_empty_filter_safety_hotel_page():
    """Verify empty filter combinations on Hotel Value Analyzer never crash."""
    at = AppTest.from_file(str(ROOT / "pages/4_🏨_Hotel_Value_Analyzer.py"), default_timeout=30)
    at.run()
    assert not at.exception

    # Require many facilities simultaneously to trigger an empty result cleanly
    at.multiselect[1].select(
        ["WiFi", "Pool", "Spa", "Gym", "Airport Shuttle", "Parking", "Sea/Scenic View"]
    ).run()
    assert not at.exception


def test_empty_filter_safety_trends_page():
    """Verify deselecting all destinations on Tourism Trends never crashes."""
    at = AppTest.from_file(str(ROOT / "pages/2_📈_Tourism_Trends.py"), default_timeout=30)
    at.run()
    assert not at.exception

    at.multiselect[0].set_value([]).run()
    assert not at.exception


def test_sentiment_single_hotel_and_forecast_variants():
    """Verify Page 5 Single Hotel scope and Page 6 Regression + Total Visitors mode."""
    at5 = AppTest.from_file(str(ROOT / "pages/5_💬_Review_Sentiment.py"), default_timeout=30)
    at5.run()
    assert not at5.exception
    at5.main.radio[0].set_value("Single Hotel").run()
    assert not at5.exception

    at6 = AppTest.from_file(
        str(ROOT / "pages/6_🔮_Demand_and_Revenue_Scenarios.py"), default_timeout=30
    )
    at6.run()
    assert not at6.exception
    at6.main.selectbox[0].select("Total Visitors").run()
    at6.main.selectbox[1].select("Seasonal Regression").run()
    assert not at6.exception
