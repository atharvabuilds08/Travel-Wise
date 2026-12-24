"""Page 7: Data Coverage, Cleaning Audit, Methodology & Limitations."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.ui import render_footer, render_hero, render_kpi_card, setup_page

data, ctx = setup_page("Data & Methodology", page_icon="📊")

render_hero(
    title="Data Coverage, Cleaning Audit & Methodology",
    subtitle=(
        "Full transparency into dataset schemas, pandas cleaning steps, analytical models, "
        "assumptions, and estimation boundaries."
    ),
    badge="Page 7 • Reproducibility & Audit",
)

st.warning(
    "**Sample data notice:** visitor trends, hotel analysis, sentiment, and demand/revenue datasets "
    "are synthetic demo data generated with seed 42. Trip Budget Planner uses separate "
    "published references and planning allowances."
)

st.subheader("💸 Pricing and route estimate")
st.markdown(
    """
    The planner calculates a return trip for 16 destinations from the origin, travelers, nights
    and style. Budget uses Indian public rail, Mid-range uses AC rail or economy flights on longer
    routes, and Rich uses business-class flight estimates. International trips include flights
    for every style. Railway fares use published base tariffs with estimated distances and charges.
    Flights use published Air India examples where available and modeled distances or cabin ratios elsewhere.
    """
)

st.markdown(
    """
    **Official accommodation rates:** there is no single official rate for a destination. Rates
    belong to a particular property and vary by dates, room, guest count, and taxes. Government
    hotel operators publish date-search or tariff pages for some destinations: [GTDC Goa tariff information](https://www.goatourismhotels.com/tariff.php),
    [RTDC official hotel booking](https://rtdc.tourism.rajasthan.gov.in/), [KTDC official reservations](https://www.ktdc.com/),
    [HPTDC official hotel booking](https://hptdchotelbooking.hp.gov.in/PublicPages/PubHome.aspx),
    and [MTDC stays](https://www.mtdc.co/stays). For Bali, Dubai, and Singapore, use the specific
    hotel's own booking page for the chosen dates. Other rooms, meals and local travel use planning allowances;
    a blank published rate means a verifiable current official figure is not shown.
    """
)

st.info(
    "Sightseeing rows are official-source examples for some destinations, not a complete attraction list. "
    "Fees depend on visitor category and date; blank prices are intentionally not guessed. Ticket "
    "examples are not individually added to the trip total."
)

# High-level coverage KPIs
total_raw = sum(r["raw_rows"] for r in data.quality_report)
total_clean = sum(r["clean_rows"] for r in data.quality_report)
total_missing_fixed = sum(r["missing_before"] - r["missing_after"] for r in data.quality_report)
total_dups_removed = sum(r["duplicates_removed"] for r in data.quality_report)

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card("Destinations Covered", str(len(data.destinations)), ", ".join(data.destinations))
with k2:
    render_kpi_card("Total Clean Records", f"{total_clean:,}", f"From {total_raw:,} raw rows")
with k3:
    render_kpi_card("Missing Cells Resolved", f"{total_missing_fixed:,}", "Interpolated / imputed", accent=True)
with k4:
    render_kpi_card("Duplicates Removed", f"{total_dups_removed:,}", "Exact key deduplication")

st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)

st.subheader("🧹 Automated Data-Quality Audit (`src/data_prep.py`)")
audit_df = pd.DataFrame(data.quality_report).rename(
    columns={
        "dataset": "Dataset",
        "raw_rows": "Raw Rows",
        "clean_rows": "Clean Rows",
        "duplicates_removed": "Duplicates Removed",
        "missing_before": "Missing (Before)",
        "missing_after": "Missing (After)",
        "destinations": "Destinations",
        "date_range": "Coverage Window",
        "actions_taken": "Cleaning Actions Applied",
    }
)
st.dataframe(audit_df, use_container_width=True, hide_index=True)

st.subheader("📐 Analytical Models & Formulas")
m_col1, m_col2 = st.columns(2)

with m_col1:
    st.markdown(
        """
        <div class="tw-card">
            <h4>1. Visitor Seasonality & Trip Budget</h4>
            <ul>
                <li><strong>Seasonal Index:</strong> Monthly destination mean ÷ overall destination mean.
                    Classified as <em>Peak (&ge; 1.12)</em>, <em>Shoulder (0.88–1.12)</em>, or <em>Off-Peak (&le; 0.88)</em>.</li>
                <li>Season labels describe sample visitor patterns; they do not change trip prices.</li>
                <li>Budget totals combine return travel, local travel, rooms, meals and sightseeing allowances.</li>
                <li>Room count assumes two travelers per room: <code>ceil(travelers / 2)</code>.</li>
            </ul>
        </div>
        <div class="tw-card">
            <h4>2. Hotel Value Score (0–100)</h4>
            <ul>
                <li>Min-max normalization within the filtered destination pool across 5 criteria:
                    Guest Rating (+), Nightly Price (&minus;), Distance to Center (&minus;),
                    log(Review Count) (+), and Facility Count (+).</li>
                <li>User weight sliders are normalized to sum to 1.0 before computing the weighted score.</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

with m_col2:
    st.markdown(
        """
        <div class="tw-card">
            <h4>3. NLP Review Sentiment & Topics</h4>
            <ul>
                <li><strong>VADER Sentiment:</strong> Rule-based lexicon scorer producing compound polarity
                    in <code>[-1, +1]</code>, mapped to 0–100 and Positive / Neutral / Negative classes.</li>
                <li><strong>Topic Extraction:</strong> Combines domain keyword tracking (Cleanliness, Location,
                    Staff, Food, Price, Amenities, Comfort) with <strong>TF-IDF + NMF</strong> latent themes.</li>
            </ul>
        </div>
        <div class="tw-card">
            <h4>4. Demand Forecasting & Revenue Scenarios</h4>
            <ul>
                <li><strong>Models:</strong> <code>statsmodels</code> Holt-Winters Exponential Smoothing
                    (12-month seasonal period) with fallback to Trend + Fourier Harmonics Linear Regression.</li>
                <li><strong>Backtesting:</strong> Trailing 12-month holdout evaluated via MAE, RMSE, and MAPE.</li>
                <li><strong>Revenue What-If:</strong> <code>Demand × Price</code> with constant-elasticity demand
                    response and an occupancy capacity ceiling.</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.subheader("📌 Key Assumptions & Limitations")
for idx, assumption in enumerate(data.assumptions, start=1):
    st.markdown(f"{idx}. {assumption}")

st.info(
    "**Extending with Real Data:** Drop real CSVs (e.g., from Kaggle, data.gov.in, or UN Tourism) "
    "into `data/` matching the column contracts in `data/data_dictionary.md`. Adding a new destination "
    "only requires appending rows — no Python code changes are needed."
)

render_footer()
