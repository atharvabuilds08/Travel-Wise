"""Automatic trip budget planner."""
import plotly.express as px
import pandas as pd
import streamlit as st
from pathlib import Path

from src.budget import RAIL_SOURCE, RAIL_UPDATE, estimate_trip_budget
from src.ui import render_footer, render_hero, setup_page

data, ctx = setup_page("Trip Budget Planner", page_icon="💰")
estimate = estimate_trip_budget(
    data.costs, data.seasonality, ctx["destination"], ctx["start_date"], ctx["end_date"],
    ctx["travelers"], ctx["trip_style"], ctx["origin"],
)
money = lambda value: f"₹{value:,.0f}"
render_hero(
    "Your estimated trip budget",
    f"{estimate.origin} → {estimate.destination} · {estimate.travelers} travelers · "
    f"{estimate.nights} nights · {estimate.trip_style}",
    "Automatic planning estimate · INR",
)
a, b, c = st.columns(3)
a.metric("Estimated total", money(estimate.total_inr))
b.metric("Per traveler", money(estimate.per_person_inr))
c.metric("Planning range", f"{money(estimate.low_inr)}–{money(estimate.high_inr)}")
st.caption("All amounts are estimates in Indian rupees. Fares and room availability can change with travel dates.")
descriptions = {
    "Budget": "Public transport in India, basic rooms, street food and inexpensive local travel.",
    "Mid-range": "AC trains or economy flights for longer journeys, comfortable rooms and casual dining.",
    "Rich": "Business-class flight estimates where available, premium rooms, dining and private local travel.",
}
st.info(descriptions[ctx["trip_style"]] + " International trips include flights in every style.")
st.subheader("Where your money goes")
breakdown = estimate.to_breakdown_df()
left, right = st.columns([1.1, 1])
with left:
    st.dataframe(
        breakdown[["Category", "Estimated Cost (INR)"]].style.format({"Estimated Cost (INR)": "₹{:,.0f}"}),
        hide_index=True, use_container_width=True,
    )
with right:
    fig = px.pie(breakdown[breakdown["Estimated Cost (INR)"] > 0], names="Category",
                 values="Estimated Cost (INR)", hole=0.55)
    st.plotly_chart(fig, use_container_width=True)
st.subheader("How the estimate is calculated")
st.write(f"**Return travel** · {estimate.transport_mode} · {money(estimate.intercity_inr)}")
st.caption(estimate.transport_basis + " Includes estimated gateway transfers where applicable.")
st.write(f"**Rooms** · {estimate.rooms} double-occupancy room(s) × {estimate.nights} nights × {money(estimate.room_rate)}")
st.caption(estimate.room_basis)
st.write(f"**Food** · {estimate.travelers} × {estimate.nights + 1} days × {money(estimate.food_rate)}")
st.write(f"**Local travel** · {estimate.travelers} × {estimate.nights + 1} days × {money(estimate.local_rate)}")
st.write(f"**Sightseeing** · {estimate.travelers} × {estimate.nights + 1} days × {money(estimate.activity_rate)}")
st.caption("Rooms assume two guests per room. Food, local travel, room and sightseeing rates are planning allowances. Entry fees and taxes may differ.")
with st.expander("Sources and price limitations"):
    if estimate.transport_source:
        st.markdown(f"[Transport reference]({estimate.transport_source})")
    st.markdown(f"[Accommodation or destination reference]({estimate.room_source})")
    st.markdown(f"[Railway base fare table]({RAIL_SOURCE}) · [Railway fare revision]({RAIL_UPDATE})")
    st.markdown("[Air India](https://www.airindia.com/) · [IRCTC](https://www.irctc.co.in/nget/train-search)")
    st.write("Air India reference fares were checked on 24 December 2026. Published one-way examples are doubled for return travel. Unlisted routes and cabins use distance or cabin-ratio estimates. Train distances and charges are approximated. Room rates use published tariffs when valid for the selected dates and planning allowances otherwise. Dining and local travel are modeled allowances. Check availability, taxes and final prices before booking.")
with st.expander("Places to visit and official guides"):
    sights = pd.read_csv(Path(__file__).resolve().parents[1] / "data" / "official_sightseeing.csv").fillna("")
    for row in sights[sights.destination == ctx["destination"]].itertuples():
        st.markdown(f"[{row.attraction}]({row.source_url})")
        st.caption(row.fee_note)
    catalog = pd.read_csv(Path(__file__).resolve().parents[1] / "data" / "budget_destinations.csv")
    guide = catalog.loc[catalog.destination == ctx["destination"], "official_destination_source"].iloc[0]
    st.markdown(f"[Official destination guide]({guide})")
    st.caption("The budget includes a general sightseeing allowance. Individual tickets may cost more or less.")
st.download_button("Download budget breakdown", breakdown.to_csv(index=False).encode("utf-8-sig"),
                   "travelwise-budget.csv", "text/csv")
render_footer()
