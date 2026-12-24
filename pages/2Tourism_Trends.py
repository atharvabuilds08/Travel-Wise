"""Page 2: Tourism Trends & Seasonality Explorer."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.charts import (
    chart_monthly_visitors,
    chart_seasonal_heatmap,
    chart_yoy_growth,
)
from src.ui import render_footer, render_hero, render_kpi_card, setup_page

data, ctx = setup_page("Tourism Trends", page_icon="📈")

render_hero(
    title="Tourism Trends & Seasonality",
    subtitle="Analyze monthly arrivals, year-over-year growth, peak/off-peak windows, and multi-destination demand.",
    badge="Page 2 • Historical Visitor Analytics",
)

visitors_df = data.visitors
all_dests = data.destinations
min_year = int(visitors_df["year"].min())
max_year = int(visitors_df["year"].max())

# Page-level filters
f1, f2, f3 = st.columns([1.4, 1.1, 1.0])
with f1:
    compare_dests = st.multiselect(
        "Destinations to Compare",
        options=all_dests,
        default=[ctx["destination"]] + [d for d in all_dests if d != ctx["destination"]][:2],
        help="Your sidebar destination is preselected along with comparison peers.",
    )
with f2:
    year_range = st.slider(
        "Year Range",
        min_value=min_year,
        max_value=max_year,
        value=(min_year, max_year),
        help="Filter the historical observation window.",
    )
with f3:
    visitor_type = st.radio(
        "Visitor Segment",
        options=["Total", "Domestic", "International"],
        horizontal=True,
        help="Switch between combined, domestic, and international arrivals.",
    )

visitor_col_map = {
    "Total": "total_visitors",
    "Domestic": "domestic_visitors",
    "International": "international_visitors",
}
v_col = visitor_col_map[visitor_type]

if not compare_dests:
    st.warning("Select at least one destination above to view tourism trends.")
    render_footer()
    st.stop()

filtered = visitors_df[
    (visitors_df["destination"].isin(compare_dests))
    & (visitors_df["year"] >= year_range[0])
    & (visitors_df["year"] <= year_range[1])
].copy()

if filtered.empty:
    st.info("No visitor records match the selected year range and destinations.")
    render_footer()
    st.stop()

# Focus destination for deep-dive YoY, heatmap, and Best Time to Visit insight
focus_dest = ctx["destination"] if ctx["destination"] in compare_dests else compare_dests[0]
focus_df = filtered[filtered["destination"] == focus_dest].copy()
season_sub = data.seasonality[data.seasonality["destination"] == focus_dest].sort_values(
    "month_num"
)

# Generate automated "Best Time to Visit" insight
month_names = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
    7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
}
peak_months = [month_names[m] for m in season_sub[season_sub["season_type"] == "Peak"]["month_num"]]
shoulder_months = [month_names[m] for m in season_sub[season_sub["season_type"] == "Shoulder"]["month_num"]]
offpeak_months = [month_names[m] for m in season_sub[season_sub["season_type"] == "Off-Peak"]["month_num"]]

st.success(
    f"**Best Time to Visit {focus_dest}:** "
    f"Peak season runs **{', '.join(peak_months) or 'N/A'}** (highest demand & vibrant atmosphere). "
    f"For balanced weather and lower hotel rates, target Shoulder months (**{', '.join(shoulder_months) or 'N/A'}**). "
    f"Budget travelers can save most during Off-Peak (**{', '.join(offpeak_months) or 'N/A'}**)."
)

# Summary KPIs for focus destination
c1, c2, c3, c4 = st.columns(4)
avg_monthly = int(focus_df[v_col].mean())
peak_row = focus_df.loc[focus_df[v_col].idxmax()]
latest_yr = focus_df[focus_df["year"] == focus_df["year"].max()][v_col].sum()
prev_yr_df = focus_df[focus_df["year"] == focus_df["year"].max() - 1]
prev_yr = prev_yr_df[v_col].sum() if not prev_yr_df.empty else 0
yoy_latest = ((latest_yr - prev_yr) / prev_yr * 100.0) if prev_yr > 0 else 0.0

with c1:
    render_kpi_card("Focus Destination", focus_dest, f"Segment: {visitor_type}")
with c2:
    render_kpi_card("Avg Monthly Visitors", f"{avg_monthly:,}", f"{year_range[0]}–{year_range[1]}")
with c3:
    render_kpi_card("All-Time Peak Month", f"{peak_row['month']:%b %Y}", f"{int(peak_row[v_col]):,} visitors", accent=True)
with c4:
    render_kpi_card("Latest YoY Change", f"{yoy_latest:+.1f}%", f"Full year {focus_df['year'].max()}")

st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)

tab_trend, tab_season, tab_table = st.tabs(
    ["📈 Multi-Destination Trends", "🗓️ Seasonality & Heatmap", "📋 Monthly Season Table"]
)

with tab_trend:
    st.plotly_chart(
        chart_monthly_visitors(
            filtered,
            visitor_col=v_col,
            title=f"Monthly {visitor_type} Visitors ({year_range[0]}–{year_range[1]})",
        ),
        use_container_width=True,
    )

    annual = (
        focus_df.groupby("year", as_index=False)[v_col]
        .sum()
        .sort_values("year")
    )
    annual["yoy_pct"] = annual[v_col].pct_change() * 100.0
    if len(annual) >= 2:
        st.plotly_chart(chart_yoy_growth(annual.dropna(subset=["yoy_pct"]), focus_dest), use_container_width=True)
    else:
        st.info("Select a range of at least 2 years to compute Year-over-Year growth.")

with tab_season:
    col_hm, col_cls = st.columns([1.4, 1])
    with col_hm:
        st.plotly_chart(
            chart_seasonal_heatmap(focus_df, focus_dest, v_col),
            use_container_width=True,
        )
    with col_cls:
        st.subheader(f"{focus_dest} Season Classification")
        season_display = season_sub[["month_num", "seasonal_index", "season_type"]].copy()
        season_display["Month"] = season_display["month_num"].map(month_names)
        season_display["Seasonal Index"] = season_display["seasonal_index"].round(2)
        season_display["Season"] = season_display["season_type"]
        st.dataframe(
            season_display[["Month", "Seasonal Index", "Season"]],
            use_container_width=True,
            hide_index=True,
            height=330,
        )

with tab_table:
    display_df = filtered[
        ["destination", "month", "domestic_visitors", "international_visitors", "total_visitors", "season_type"]
    ].copy()
    display_df["month"] = display_df["month"].dt.strftime("%Y-%m")
    st.dataframe(display_df, use_container_width=True, hide_index=True)

render_footer()
