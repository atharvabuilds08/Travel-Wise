"""Automatic INR trip planning using published fare references and explicit allowances."""
from __future__ import annotations

import math
from bisect import bisect_left
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from statistics import median

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
RAIL_SOURCE = "https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/jun/doc2025630579301.pdf"
RAIL_UPDATE = "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2226596&lang=2&reg=48"

# City centres and common air/rail gateways. Distances are planning approximations.
CITIES = {
    "Ahmedabad": (23.03,72.58), "Bengaluru": (12.97,77.59),
    "Chennai": (13.08,80.27), "Delhi": (28.61,77.21),
    "Hyderabad": (17.39,78.49), "Kolkata": (22.57,88.36),
    "Mumbai": (19.08,72.88), "Pune": (18.52,73.86),
    "Goa": (15.49,73.83), "Jaipur": (26.91,75.79),
    "Kerala": (9.97,76.28), "Manali": (32.24,77.19),
    "Bali": (-8.41,115.19), "Dubai": (25.20,55.27),
    "Singapore": (1.35,103.82), "Agra": (27.18,78.01),
    "Varanasi": (25.32,82.97), "Udaipur": (24.59,73.71),
    "Leh": (34.15,77.58), "Amritsar": (31.63,74.87),
    "Rishikesh": (30.09,78.27), "Darjeeling": (27.04,88.26),
    "Mysuru": (12.30,76.65),
}
GATEWAYS = {
    "Goa": (15.38,73.83), "Kerala": (10.15,76.39),
    "Manali": (31.88,77.15), "Bali": (-8.75,115.17),
    "Dubai": (25.25,55.37), "Singapore": (1.36,103.99),
    "Rishikesh": (30.19,78.18), "Darjeeling": (26.68,88.33),
}
INTERNATIONAL = {"Bali", "Dubai", "Singapore"}
ORIGINS = ["Ahmedabad","Bengaluru","Chennai","Delhi","Hyderabad","Kolkata","Mumbai","Pune"]

def distance(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2-p1, math.radians(b[1]-a[1])
    h = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 12742 * math.asin(min(1, math.sqrt(h)))

@lru_cache(maxsize=1)
def references():
    return (
        pd.read_csv(DATA / "planning_costs.csv").set_index("destination"),
        pd.read_csv(DATA / "airfare_reference.csv"),
        pd.read_csv(DATA / "rail_non_ac.csv"),
        pd.read_csv(DATA / "rail_ac.csv"),
    )

def flight_fare(origin, dest, rich):
    flights = references()[1]
    direct = flights[(flights.origin == origin) & (flights.destination == dest)]
    same_region = flights[flights.destination.isin(INTERNATIONAL) == (dest in INTERNATIONAL)]
    ratio = median((same_region.business_one_way_inr / same_region.economy_one_way_inr).dropna())
    if not direct.empty:
        row = direct.iloc[0]
        economy = float(row.economy_one_way_inr)
        business = row.business_one_way_inr
        fare = float(business) if rich and pd.notna(business) else economy * (ratio if rich else 1)
        basis = "Published one-way Air India example, doubled for return travel."
        if rich and pd.isna(business):
            basis = "Business fare modeled from published economy and the median cabin ratio."
        return fare, basis, row.source_url
    target = GATEWAYS.get(dest, CITIES[dest])
    km = max(100, distance(CITIES[origin], target))
    candidates = []
    for row in same_region.itertuples():
        if row.origin == row.destination:
            continue
        ref_km = max(100, distance(CITIES[row.origin], GATEWAYS.get(row.destination, CITIES[row.destination])))
        candidates.append((float(row.economy_one_way_inr) / ref_km, row.source_url))
    rate = median(x[0] for x in candidates)
    floor = 8000 if dest in INTERNATIONAL else 2800
    economy = max(floor, km * rate)
    return economy * (ratio if rich else 1), "Distance-based planning estimate from published airline examples. Route-specific fare unavailable.", "https://www.airindia.com/"

def rail_fare(km, ac):
    table = references()[3 if ac else 2]
    upper = table.upper_km.tolist()
    idx = min(bisect_left(upper, km), len(upper)-1)
    row = table.iloc[idx]
    base = float(row.ac3 if ac else (row.second if km <= 300 else row.sleeper))
    if km > upper[-1]:
        base *= km / upper[-1]
    # Approximate reservation/superfast charges and the December 2025 fare revision.
    return (base + 0.02 * km + (85 if ac else 50)) * (1.05 if ac else 1)

@dataclass
class BudgetEstimate:
    destination: str
    origin: str
    nights: int
    travelers: int
    rooms: int
    trip_style: str
    season_type: str
    season_multiplier: float
    transport_inr: float
    accommodation_inr: float
    food_inr: float
    activities_inr: float
    total_inr: float
    per_person_inr: float
    low_inr: float
    expected_inr: float
    high_inr: float
    intercity_inr: float
    local_inr: float
    room_rate: float
    food_rate: float
    local_rate: float
    activity_rate: float
    transport_mode: str
    transport_basis: str
    transport_source: str
    room_source: str
    room_basis: str

    def to_breakdown_df(self):
        rows = [
            ("Return travel and gateway transfers", self.intercity_inr),
            ("Local transport", self.local_inr),
            ("Accommodation", self.accommodation_inr),
            ("Food & dining", self.food_inr),
            ("Sightseeing allowance", self.activities_inr),
        ]
        df = pd.DataFrame(rows, columns=["Category", "Estimated Cost (INR)"])
        df["Share (%)"] = df["Estimated Cost (INR)"] / max(1, self.total_inr) * 100
        return df

def compute_trip_seasonality(seasonality_df, destination, start_date, end_date):
    if seasonality_df.empty:
        return 1.0, "Unrated"
    rows = seasonality_df[seasonality_df.destination == destination]
    if rows.empty:
        return 1.0, "Unrated"
    months = pd.date_range(pd.Timestamp(start_date).replace(day=1), pd.Timestamp(max(start_date,end_date)).replace(day=1), freq="MS").month
    values = rows[rows.month_num.isin(months)].seasonal_index
    if values.empty:
        return 1.0, "Unrated"
    value = float(values.mean())
    return 1.0, "Peak" if value >= 1.12 else "Off-Peak" if value <= 0.88 else "Shoulder"

def estimate_trip_budget(costs_df, seasonality_df, destination: str, start_date: date,
                         end_date: date, travelers=2, trip_style="Mid-range", origin="Delhi"):
    profiles = references()[0]
    style = {"Budget":"budget", "Mid-range":"mid", "Rich":"rich", "Luxury":"rich"}.get(trip_style)
    if style is None or destination not in profiles.index or origin not in CITIES or travelers < 1:
        raise ValueError("Choose a supported route, style and positive traveler count.")
    nights = max(1, (end_date - start_date).days)
    days, rooms = nights + 1, math.ceil(travelers / 2)
    profile = profiles.loc[destination]
    room = float(profile[f"{style}_room"])
    room_source = str(profile.room_reference)
    room_basis = "Destination planning allowance"
    published = pd.read_csv(DATA / "published_rooms.csv")
    matches = published[(published.destination == destination) &
                        (published.style == ("Rich" if style == "rich" else "Mid-range" if style == "mid" else "Budget"))]
    if not matches.empty:
        r = matches.iloc[0]
        if pd.Timestamp(r.valid_from).date() <= start_date and end_date <= pd.Timestamp(r.valid_to).date():
            room, room_source = float(r.room_rate), str(r.source)
            room_basis = str(r.property) + " published tariff, before applicable taxes."
    food = float(profile[f"{style}_food"])
    local = float(profile[f"{style}_local"])
    activity = float(profile.activity)
    gateway = GATEWAYS.get(destination, CITIES[destination])
    km = distance(CITIES[origin], gateway)
    international = destination in INTERNATIONAL
    if origin == destination or km < 35:
        mode, basis, source, return_fare = "Local travel", "No intercity journey for this route.", "", 0
    elif international or style == "rich" or (style == "mid" and km * 1.25 > 1200):
        one_way, basis, source = flight_fare(origin, destination, style == "rich")
        mode = "Business-class flight" if style == "rich" else "Economy flight"
        return_fare = 2 * one_way
        basis += " Cabin and connections depend on availability."
    else:
        ac = style == "mid"
        mode = "AC 3-tier train" if ac else ("Second-class train" if km * 1.25 <= 300 else "Sleeper train")
        return_fare = 2 * rail_fare(max(50, km * 1.25), ac)
        basis = "Railway base tariff with estimated rail distance, charges and fare revision. Check train availability."
        source = RAIL_SOURCE
    # Estimated return road transfer from the gateway, shared across travelers.
    transfer = 0
    if destination in GATEWAYS and origin != destination and km >= 35:
        transfer_km = distance(gateway, CITIES[destination])
        if transfer_km > 10:
            transfer = 2 * transfer_km * (2 if style == "budget" else 4 if style == "mid" else 9) * travelers
    intercity = round(return_fare * travelers + transfer)
    local_total = round(local * travelers * days)
    accommodation = room * rooms * nights
    food_total = food * travelers * days
    activities = activity * travelers * days
    total = intercity + local_total + accommodation + food_total + activities
    _, season = compute_trip_seasonality(seasonality_df, destination, start_date, end_date)
    return BudgetEstimate(destination, origin, nights, travelers, rooms, trip_style, season, 1.0,
        intercity+local_total, accommodation, food_total, activities, total, total/travelers,
        total*0.75, total, total*1.4, intercity, local_total, room, food, local, activity,
        mode, basis, source, room_source, room_basis)

def compare_destination_budgets(costs_df, seasonality_df, start_date, end_date, travelers=2,
                                trip_style="Mid-range", origin="Delhi"):
    records = []
    for dest in sorted(references()[0].index):
        e = estimate_trip_budget(costs_df, seasonality_df, dest, start_date, end_date, travelers, trip_style, origin)
        records.append({"Destination":dest, "Season":e.season_type, "Season Multiplier":1.0,
            "Transport (INR)":e.transport_inr, "Accommodation (INR)":e.accommodation_inr,
            "Food (INR)":e.food_inr, "Activities (INR)":e.activities_inr,
            "Total Estimate (INR)":e.total_inr, "Per Person (INR)":e.per_person_inr})
    return pd.DataFrame(records).sort_values("Total Estimate (INR)").reset_index(drop=True)
