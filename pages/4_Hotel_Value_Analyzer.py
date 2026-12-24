"""Page 4: Hotel Value Analyzer & Side-by-Side Comparison."""

from __future__ import annotations

import streamlit as st

from src.charts import chart_hotel_radar, chart_hotel_scatter
from src.data_prep import convert_currency, currency_symbol, format_currency
from src.hotels import DEFAULT_WEIGHTS, compute_value_scores, filter_hotels
from src.ui import render_footer, render_hero, render_kpi_card, setup_page

data, ctx = setup_page("Hotel Value Analyzer", page_icon="🏨")

dest = ctx["destination"]
currency = ctx["currency"]
sym = currency_symbol(currency)

render_hero(
    title="Hotel Value Analyzer",
    subtitle=(
        f"Filter stays in <strong>{dest}</strong>, tune transparent Value Score weights, "
        f"and compare up to 3 top picks side by side."
    ),
    badge="Page 4 • Multi-Criteria Hotel Scoring",
)

dest_hotels_all = data.hotels[data.hotels["destination"] == dest].copy()
if dest_hotels_all.empty:
    st.warning(f"No hotel listings found for {dest}.")
    render_footer()
    st.stop()

# Filter controls & Value Score weights
with st.expander("🎛️ Filter Hotels & Adjust Value Score Weights", expanded=True):
    fc1, fc2, fc3, fc4 = st.columns(4)
    min_p_inr = float(dest_hotels_all["price_per_night_inr"].min())
    max_p_inr = float(dest_hotels_all["price_per_night_inr"].max())
    min_p_disp = int(convert_currency(min_p_inr, currency))
    max_p_disp = max(min_p_disp + 10, int(convert_currency(max_p_inr, currency)) + 1)

    with fc1:
        price_range_disp = st.slider(
            f"Nightly Price ({sym})",
            min_value=min_p_disp,
            max_value=max_p_disp,
            value=(min_p_disp, max_p_disp),
        )
    with fc2:
        min_rating = st.slider(
            "Minimum Rating",
            min_value=2.5,
            max_value=5.0,
            value=3.0,
            step=0.1,
        )
    with fc3:
        max_dist = st.slider(
            "Max Distance to Center (km)",
            min_value=1.0,
            max_value=float(dest_hotels_all["distance_to_center_km"].max()) + 1.0,
            value=float(dest_hotels_all["distance_to_center_km"].max()) + 1.0,
            step=0.5,
        )
    with fc4:
        avail_stars = sorted(dest_hotels_all["star_category"].unique().tolist())
        selected_stars = st.multiselect(
            "Star Category",
            options=avail_stars,
            default=avail_stars,
        )

    all_facs = sorted({f for flist in dest_hotels_all["facilities_list"] for f in flist})
    selected_facs = st.multiselect(
        "Required Facilities",
        options=all_facs,
        default=[],
        help="Show only hotels that offer every selected amenity.",
    )

    st.markdown("**Value Score Weights** *(automatically normalized to 100%)*")
    wc1, wc2, wc3, wc4, wc5 = st.columns(5)
    with wc1:
        w_rating = st.slider("Rating Weight", 0, 100, int(DEFAULT_WEIGHTS["rating"] * 100))
    with wc2:
        w_price = st.slider("Price Weight", 0, 100, int(DEFAULT_WEIGHTS["price"] * 100))
    with wc3:
        w_distance = st.slider("Distance Weight", 0, 100, int(DEFAULT_WEIGHTS["distance"] * 100))
    with wc4:
        w_reviews = st.slider("Reviews Weight", 0, 100, int(DEFAULT_WEIGHTS["reviews"] * 100))
    with wc5:
        w_facilities = st.slider("Facilities Weight", 0, 100, int(DEFAULT_WEIGHTS["facilities"] * 100))

# Convert display price filter back to INR for canonical filtering
factor_to_inr = 84.0 if currency == "USD" else 1.0
filtered = filter_hotels(
    dest_hotels_all,
    destination=dest,
    min_price_inr=price_range_disp[0] * factor_to_inr - 1,
    max_price_inr=price_range_disp[1] * factor_to_inr + 1,
    min_rating=min_rating,
    max_distance_km=max_dist,
    stars=selected_stars if selected_stars else None,
    required_facilities=selected_facs if selected_facs else None,
)

if selected_stars == []:
    st.info("Select at least one star category to display matching hotels.")
    render_footer()
    st.stop()

if filtered.empty:
    st.info(
        "No hotels match your current filter combination. Try widening the price slider, "
        "lowering the minimum rating, or removing a required facility."
    )
    render_footer()
    st.stop()

scored = compute_value_scores(
    filtered,
    weights={
        "rating": w_rating,
        "price": w_price,
        "distance": w_distance,
        "reviews": w_reviews,
        "facilities": w_facilities,
    },
)

# Top 3 Picks KPI row
st.subheader(f"🏆 Top Value Picks in {dest}")
top_picks = scored.head(3)
pick_cols = st.columns(len(top_picks))
for idx, (_, row) in enumerate(top_picks.iterrows()):
    with pick_cols[idx]:
        render_kpi_card(
            label=f"#{idx + 1} Value Pick • {int(row['star_category'])}★",
            value=str(row["name"]),
            subtext=(
                f"Value Score: {row['value_score']:.1f}/100 • "
                f"{format_currency(row['price_per_night_inr'], currency)}/night • "
                f"{row['rating']:.2f}★"
            ),
            accent=(idx == 0),
        )

st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)

# Price vs Rating scatter
st.plotly_chart(chart_hotel_scatter(scored, currency), use_container_width=True)

# Sortable Hotel Table
st.subheader("📋 Matching Hotels (Sortable)")
table_df = scored[
    [
        "name",
        "star_category",
        "price_per_night_inr",
        "rating",
        "review_count",
        "distance_to_center_km",
        "value_score",
        "facilities",
    ]
].copy()
table_df["price_display"] = table_df["price_per_night_inr"].apply(
    lambda v: round(convert_currency(v, currency), 0)
)
table_df = table_df.rename(
    columns={
        "name": "Hotel",
        "star_category": "Stars",
        "price_display": f"Price/Night ({sym})",
        "rating": "Rating",
        "review_count": "Reviews",
        "distance_to_center_km": "Distance (km)",
        "value_score": "Value Score",
        "facilities": "Facilities",
    }
).drop(columns=["price_per_night_inr"])

st.dataframe(table_df, use_container_width=True, hide_index=True)

# Side-by-side comparison of up to 3 hotels
st.markdown("---")
st.subheader("⚖️ Side-by-Side Hotel Comparison (Up to 3)")
hotel_names = scored["name"].tolist()
compare_names = st.multiselect(
    "Select up to 3 hotels to compare",
    options=hotel_names,
    default=hotel_names[: min(3, len(hotel_names))],
    max_selections=3,
)

if compare_names:
    comp_subset = scored[scored["name"].isin(compare_names)].copy()
    c_radar, c_specs = st.columns([1.2, 1])
    with c_radar:
        st.plotly_chart(chart_hotel_radar(comp_subset), use_container_width=True)
    with c_specs:
        spec_view = comp_subset[
            [
                "name",
                "star_category",
                "rating",
                "distance_to_center_km",
                "review_count",
                "value_score",
            ]
        ].copy()
        spec_view[f"Price ({sym})"] = comp_subset["price_per_night_inr"].apply(
            lambda v: format_currency(v, currency)
        )
        spec_view = spec_view.rename(
            columns={
                "name": "Hotel",
                "star_category": "Stars",
                "rating": "Rating",
                "distance_to_center_km": "Dist (km)",
                "review_count": "Reviews",
                "value_score": "Value Score",
            }
        )
        st.dataframe(spec_view, use_container_width=True, hide_index=True)
else:
    st.info("Pick 1 to 3 hotels above to generate the radar comparison chart.")

render_footer()
