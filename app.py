"""TravelWise: Tourism Planning & Market Insights Platform (Home / Trip Overview)."""

from __future__ import annotations

import streamlit as st

from src.budget import compute_trip_seasonality
from src.charts import chart_monthly_visitors
from src.forecasting import run_demand_forecast
from src.hotels import compute_value_scores, filter_hotels
from src.sentiment import analyze_reviews, score_reviews_vader
from src.ui import (
    render_footer,
    render_hero,
    render_kpi_card,
    setup_page,
)

data, ctx = setup_page("Home / Trip Overview", page_icon="🧭")
st.markdown("[← Return to the TravelWise trip planner](/)")

dest = ctx["destination"]

render_hero(
    title="TravelWise: Tourism Planning & Market Insights",
    subtitle=(
        f"Explore seasonal trends, trip budgets, hotel value scores, NLP review sentiment, "
        f"and demand forecasts for <strong>{dest}</strong> and {len(data.destinations) - 1} other destinations. "
        f"<em>(Powered by reproducible synthetic sample data.)</em>"
    ),
    badge="Interactive Tourism Analytics • Sample Data",
)

# Compute live KPI summaries for the active sidebar selection
_, season_type = compute_trip_seasonality(
    data.seasonality, dest, ctx["start_date"], ctx["end_date"]
)

dest_hotels = compute_value_scores(filter_hotels(data.hotels, destination=dest))
best_hotel = dest_hotels.sort_values(["rating", "value_score"], ascending=False).iloc[0] if not dest_hotels.empty else None

scored_reviews = score_reviews_vader(data.reviews)
sent_summary = analyze_reviews(scored_reviews, destination=dest)

with st.spinner("Computing demand outlook..."):
    fc = run_demand_forecast(
        data.revenue, destination=dest, target_col="demand_rooms", horizon_months=6
    )
next_month_demand = int(round(fc.forecast_df["forecast"].iloc[0])) if not fc.forecast_df.empty else 0

# Row of 5 KPI cards
k1, k2, k3, k4, k5 = st.columns(5)
with k1:
    render_kpi_card(
        label="Season Type",
        value=season_type,
        subtext="Visitor season pattern; not a price forecast",
    )
with k2:
    render_kpi_card(
        label="Trip Budget",
        value="Automatic",
        subtext="Open the planner for an INR estimate",
        accent=True,
    )
with k3:
    if best_hotel is not None:
        render_kpi_card(
            label="Best-Rated Hotel",
            value=f"{best_hotel['rating']:.2f} ★",
            subtext=str(best_hotel["name"]),
        )
    else:
        render_kpi_card(label="Best-Rated Hotel", value="N/A", subtext="No listings found")
with k4:
    render_kpi_card(
        label="Sentiment Score",
        value=f"{sent_summary.sentiment_index_100:.1f} / 100",
        subtext=f"{sent_summary.positive_pct:.0f}% positive ({len(sent_summary.scored_df)} reviews)",
    )
with k5:
    render_kpi_card(
        label="Expected Demand",
        value=f"{next_month_demand:,}",
        subtext="Next-month room-nights (Est.)",
        accent=True,
    )

st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

# Quick visual preview + How to Use guide
left_col, right_col = st.columns([1.35, 1])

with left_col:
    st.subheader(f"📈 {dest} Visitor Momentum")
    dest_vis = data.visitors[data.visitors["destination"] == dest]
    if not dest_vis.empty:
        fig_vis = chart_monthly_visitors(
            dest_vis,
            visitor_col="total_visitors",
            title=f"{dest}: Monthly Total Visitors (Sample Data)",
        )
        st.plotly_chart(fig_vis, use_container_width=True)
    else:
        st.info("No visitor trend rows found for this destination.")

with right_col:
    st.subheader("💰 Plan your trip")
    st.info(
        "Open Trip Budget Planner to calculate your total automatically from your route, "
        "travelers, nights and trip style. The planner includes transport, rooms, food and sightseeing."
    )

st.markdown("---")
st.subheader("🧭 How to Use TravelWise")

g1, g2, g3 = st.columns(3)
with g1:
    st.markdown(
        """
        <div class="tw-card">
            <h4>1. Configure Your Trip</h4>
            <p>Use the <strong>left sidebar</strong> to pick a destination, travel dates, group size,
            trip style (Budget / Mid-range / Rich), and display currency (INR or USD).
            Your selection stays synced across every page.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
with g2:
    st.markdown(
        """
        <div class="tw-card">
            <h4>2. Plan & Compare</h4>
            <p>Visit <strong>Tourism Trends</strong> for peak/off-peak timing, <strong>Trip Budget Planner</strong>
            for an automatic itemized estimate, and <strong>Hotel Value Analyzer</strong> to rank stays
            with custom Value Score sliders.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
with g3:
    st.markdown(
        """
        <div class="tw-card">
            <h4>3. Analyze Market Signals</h4>
            <p>Inspect NLP themes in <strong>Review Sentiment</strong>, test pricing and occupancy
            what-ifs in <strong>Demand & Revenue Scenarios</strong>, and review cleaning audits in
            <strong>Data & Methodology</strong>.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

render_footer()
