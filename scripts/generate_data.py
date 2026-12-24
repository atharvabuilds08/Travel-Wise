"""Reproducible synthetic dataset generator for TravelWise.

Generates five CSV files in `data/` using a fixed random seed (SEED = 42):
1. tourism_visitors.csv  - Monthly domestic & international visitors (2021-2026)
2. destination_costs.csv - Transport, tiered accommodation, food & activity costs (INR)
3. hotels.csv            - Hotel listings with pricing, ratings, distance & facilities
4. reviews.csv           - Traveler text reviews, ratings, and dates
5. revenue.csv           - Monthly average room price, occupancy, demand, and revenue

All datasets are clearly synthetic sample data designed to mirror real tourism
seasonality, post-2021 growth trends, and realistic data quality imperfections
(missing values, whitespace, and occasional duplicates) for the cleaning pipeline.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


# Destination profiles: adding a new destination here (or in CSVs) extends the dataset.
DESTINATIONS = {
    "Goa": {
        "country": "India",
        "region_type": "Beach & Nightlife",
        "base_dom": 420_000,
        "base_intl": 68_000,
        "growth_rate": 0.075,
        # Month indices 1..12 seasonal multipliers (peak Nov-Feb, monsoon dip Jun-Sep)
        "season": [1.42, 1.35, 1.05, 0.88, 0.78, 0.55, 0.50, 0.54, 0.65, 1.02, 1.38, 1.55],
        "transport_inr": 8_500,
        "accom_budget": 2_200,
        "accom_mid": 5_800,
        "accom_lux": 16_500,
        "food_day": 1_500,
        "act_day": 1_800,
        "base_adr": 6_400,
        "capacity_rooms": 32_000,
    },
    "Jaipur": {
        "country": "India",
        "region_type": "Heritage & Culture",
        "base_dom": 340_000,
        "base_intl": 74_000,
        "growth_rate": 0.068,
        # Peak Oct-Mar, hot summer May-Aug
        "season": [1.38, 1.32, 1.15, 0.78, 0.58, 0.52, 0.58, 0.64, 0.85, 1.24, 1.44, 1.48],
        "transport_inr": 6_800,
        "accom_budget": 1_800,
        "accom_mid": 4_900,
        "accom_lux": 15_500,
        "food_day": 1_200,
        "act_day": 1_400,
        "base_adr": 5_500,
        "capacity_rooms": 24_000,
    },
    "Kerala": {
        "country": "India",
        "region_type": "Backwaters & Nature",
        "base_dom": 380_000,
        "base_intl": 62_000,
        "growth_rate": 0.072,
        # Peak Oct-Mar, monsoon Jun-Aug still has Ayurveda wellness baseline
        "season": [1.35, 1.28, 1.12, 0.92, 0.82, 0.66, 0.68, 0.72, 0.90, 1.16, 1.34, 1.46],
        "transport_inr": 9_500,
        "accom_budget": 2_100,
        "accom_mid": 5_400,
        "accom_lux": 15_000,
        "food_day": 1_300,
        "act_day": 1_650,
        "base_adr": 5_900,
        "capacity_rooms": 28_000,
    },
    "Manali": {
        "country": "India",
        "region_type": "Mountains & Adventure",
        "base_dom": 260_000,
        "base_intl": 18_000,
        "growth_rate": 0.082,
        # Dual peak: Summer escape (Apr-Jun) and Snow winter (Dec-Jan)
        "season": [1.22, 0.88, 0.94, 1.25, 1.48, 1.52, 0.62, 0.58, 0.85, 1.05, 0.98, 1.40],
        "transport_inr": 7_200,
        "accom_budget": 1_600,
        "accom_mid": 4_200,
        "accom_lux": 11_500,
        "food_day": 1_100,
        "act_day": 1_750,
        "base_adr": 4_600,
        "capacity_rooms": 16_500,
    },
    "Mumbai": {
        "country": "India",
        "region_type": "Urban & Business",
        "base_dom": 510_000,
        "base_intl": 125_000,
        "growth_rate": 0.060,
        # Steadier year-round corporate + leisure, dip in heavy Jul-Aug rains
        "season": [1.18, 1.16, 1.08, 0.98, 0.92, 0.78, 0.72, 0.76, 0.92, 1.10, 1.20, 1.26],
        "transport_inr": 6_500,
        "accom_budget": 2_800,
        "accom_mid": 7_200,
        "accom_lux": 19_500,
        "food_day": 1_800,
        "act_day": 1_600,
        "base_adr": 8_200,
        "capacity_rooms": 42_000,
    },
    "Bali": {
        "country": "Indonesia",
        "region_type": "Island & Wellness",
        "base_dom": 195_000,
        "base_intl": 340_000,
        "growth_rate": 0.092,
        # Dry season Jun-Sep + Dec holidays
        "season": [0.78, 0.72, 0.82, 0.96, 1.08, 1.32, 1.46, 1.48, 1.30, 1.06, 0.84, 1.36],
        "transport_inr": 36_000,
        "accom_budget": 2_400,
        "accom_mid": 6_500,
        "accom_lux": 21_000,
        "food_day": 1_900,
        "act_day": 2_600,
        "base_adr": 7_900,
        "capacity_rooms": 38_000,
    },
    "Dubai": {
        "country": "UAE",
        "region_type": "Luxury & Shopping",
        "base_dom": 140_000,
        "base_intl": 460_000,
        "growth_rate": 0.085,
        # Peak Nov-Mar, hot summer Jun-Aug
        "season": [1.40, 1.34, 1.22, 0.96, 0.74, 0.58, 0.54, 0.58, 0.82, 1.12, 1.38, 1.50],
        "transport_inr": 28_000,
        "accom_budget": 4_200,
        "accom_mid": 10_500,
        "accom_lux": 29_000,
        "food_day": 2_800,
        "act_day": 3_800,
        "base_adr": 12_800,
        "capacity_rooms": 52_000,
    },
    "Singapore": {
        "country": "Singapore",
        "region_type": "City & Family",
        "base_dom": 110_000,
        "base_intl": 410_000,
        "growth_rate": 0.078,
        # Mild seasonality, peaks Jun-Aug and Dec-Jan
        "season": [1.14, 1.04, 0.96, 0.94, 0.98, 1.18, 1.26, 1.22, 0.96, 0.98, 1.04, 1.30],
        "transport_inr": 31_000,
        "accom_budget": 4_800,
        "accom_mid": 11_800,
        "accom_lux": 31_500,
        "food_day": 2_600,
        "act_day": 3_400,
        "base_adr": 13_600,
        "capacity_rooms": 36_000,
    },
}

HOTEL_PREFIXES = [
    "Azure", "Lotus", "Grand", "Horizon", "Saffron", "Emerald",
    "Serene", "Coral", "Royal", "Breeze", "Cedar", "Velvet",
]
HOTEL_SUFFIXES = [
    "Bay Resort", "Palace Inn", "Suites", "Retreat", "Boutique Stay",
    "Residency", "Villas", "View Hotel", "Plaza", "Haven", "Lodge", "Grandeur",
]
FACILITY_POOL = [
    "WiFi", "Breakfast", "Pool", "Spa", "Gym",
    "Airport Shuttle", "Restaurant", "Parking", "Room Service", "Sea/Scenic View",
]

POSITIVE_TEMPLATES = [
    "Spotless rooms, attentive staff, and a fantastic location near the main attractions. Breakfast spread was delicious and great value for the price.",
    "Loved the warm hospitality and clean amenities. The pool area is relaxing and WiFi worked seamlessly throughout our stay.",
    "Incredible stay! Rooms felt spacious and modern, housekeeping was super prompt, and the in-house food exceeded expectations.",
    "Great location within easy reach of local sights. Friendly front desk staff gave wonderful dining tips and check-in was effortless.",
    "Worth every rupee. Peaceful ambiance, comfortable beds, delicious local breakfast, and spotless bathrooms.",
    "Highlight of our trip. Scenic views from the balcony, clean facilities, and helpful concierge service from start to finish.",
]
MIXED_TEMPLATES = [
    "Decent location and polite staff, though the room felt slightly dated and breakfast choices were somewhat limited for the price.",
    "Good overall value and clean beds, but street noise at night and slow check-in took away a little from the experience.",
    "Lovely pool and helpful reception team, however WiFi was spotty in the evenings and restaurant prices felt a bit steep.",
    "Comfortable stay close to the center. Housekeeping was good, though bathroom fixtures need minor maintenance.",
]
NEGATIVE_TEMPLATES = [
    "Disappointing value for money. Room cleanliness was below expectations and air conditioning struggled during the afternoon.",
    "Overpriced for what is offered. Slow staff response, noisy hallways, and lukewarm breakfast buffet.",
    "Location is convenient, but the room smelled damp, towels looked worn, and reception took forever to resolve billing issues.",
]


def generate_visitors_and_revenue(rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate 6 years (2021-01 to 2026-12) of monthly visitor and revenue records."""
    months = pd.date_range("2021-01-01", "2026-12-01", freq="MS")
    visitor_rows = []
    revenue_rows = []

    for dest, cfg in DESTINATIONS.items():
        for idx, dt in enumerate(months):
            year_offset = idx / 12.0
            # Post-2021 recovery curve + steady compound annual growth
            recovery_factor = 0.72 + 0.28 * min(1.0, idx / 18.0)
            trend = recovery_factor * ((1 + cfg["growth_rate"]) ** year_offset)
            s_mult = cfg["season"][dt.month - 1]

            dom_noise = rng.normal(1.0, 0.045)
            intl_noise = rng.normal(1.0, 0.065)

            domestic = int(max(5_000, cfg["base_dom"] * trend * s_mult * dom_noise))
            # International rebound lagged slightly in 2021
            intl_recovery = 0.45 + 0.55 * min(1.0, idx / 22.0)
            international = int(max(1_000, cfg["base_intl"] * intl_recovery * ((1 + cfg["growth_rate"]) ** year_offset) * s_mult * intl_noise))

            visitor_rows.append(
                {
                    "destination": dest,
                    "month": dt.strftime("%Y-%m-%d"),
                    "domestic_visitors": domestic,
                    "international_visitors": international,
                }
            )

            # Revenue dynamics: ADR rises ~5% yearly and increases during peak season
            inflation = (1.052) ** year_offset
            seasonal_rate_boost = 0.82 + 0.28 * s_mult
            avg_price = round(cfg["base_adr"] * inflation * seasonal_rate_boost * rng.normal(1.0, 0.03), 0)

            base_occ = 0.56 * s_mult * (0.85 + 0.15 * min(1.0, idx / 18.0))
            occupancy = float(np.clip(base_occ * rng.normal(1.0, 0.04), 0.28, 0.94))
            demand_rooms = int(round(cfg["capacity_rooms"] * 30 * occupancy))
            revenue_inr = float(round(demand_rooms * avg_price, 2))

            revenue_rows.append(
                {
                    "destination": dest,
                    "month": dt.strftime("%Y-%m-%d"),
                    "avg_price_inr": avg_price,
                    "occupancy_rate": round(occupancy, 4),
                    "demand_rooms": demand_rooms,
                    "revenue_inr": revenue_inr,
                }
            )

    visitors_df = pd.DataFrame(visitor_rows)
    revenue_df = pd.DataFrame(revenue_rows)

    # Introduce ~1.5% realistic missing values & 2 duplicate rows for cleaning pipeline demonstration
    for col in ["domestic_visitors", "international_visitors"]:
        mask = rng.random(len(visitors_df)) < 0.015
        visitors_df.loc[mask, col] = np.nan
    visitors_df = pd.concat([visitors_df, visitors_df.iloc[[3, 45]]], ignore_index=True)

    for col in ["avg_price_inr", "occupancy_rate"]:
        mask = rng.random(len(revenue_df)) < 0.015
        revenue_df.loc[mask, col] = np.nan

    return visitors_df, revenue_df


def generate_destination_costs() -> pd.DataFrame:
    """Create destination-level baseline cost table in INR."""
    rows = []
    for dest, cfg in DESTINATIONS.items():
        rows.append(
            {
                "destination": dest,
                "country": cfg["country"],
                "region_type": cfg["region_type"],
                "transport_inr": cfg["transport_inr"],
                "accom_budget_inr": cfg["accom_budget"],
                "accom_midrange_inr": cfg["accom_mid"],
                "accom_luxury_inr": cfg["accom_lux"],
                "food_per_day_inr": cfg["food_day"],
                "activities_per_day_inr": cfg["act_day"],
            }
        )
    return pd.DataFrame(rows)


def generate_hotels_and_reviews(rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate 12 hotels per destination (96 total) and ~15 reviews per hotel."""
    hotel_rows = []
    review_rows = []

    star_tiers = [2, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 2]
    review_dates = pd.date_range("2023-01-05", "2026-11-28", freq="D")

    for d_idx, (dest, cfg) in enumerate(DESTINATIONS.items()):
        for h_idx in range(12):
            stars = star_tiers[h_idx]
            name = f"{HOTEL_PREFIXES[(d_idx + h_idx) % len(HOTEL_PREFIXES)]} {dest} {HOTEL_SUFFIXES[h_idx]}"
            if stars <= 2:
                base_price = cfg["accom_budget"] * rng.uniform(0.85, 1.25)
                base_rating = rng.uniform(3.4, 4.3)
                n_fac = int(rng.integers(3, 6))
            elif stars <= 4:
                base_price = cfg["accom_mid"] * rng.uniform(0.75, 1.35)
                base_rating = rng.uniform(3.8, 4.7)
                n_fac = int(rng.integers(5, 9))
            else:
                base_price = cfg["accom_lux"] * rng.uniform(0.80, 1.40)
                base_rating = rng.uniform(4.2, 4.95)
                n_fac = int(rng.integers(7, 11))

            # Ensure price/rating variety (some high-value gems and some overpriced hotels)
            if h_idx in (2, 6):
                base_price *= 0.82
                base_rating = min(4.9, base_rating + 0.25)
            elif h_idx == 10:
                base_price *= 1.22
                base_rating = max(3.5, base_rating - 0.35)

            distance_km = round(float(rng.uniform(0.3, 12.5)), 1)
            review_count = int(rng.integers(65, 1_450))
            chosen_fac = sorted(rng.choice(FACILITY_POOL, size=n_fac, replace=False).tolist())
            # Guarantee WiFi on nearly all properties
            if "WiFi" not in chosen_fac and rng.random() > 0.1:
                chosen_fac = sorted(["WiFi"] + chosen_fac[:-1])

            hotel_rows.append(
                {
                    "name": name,
                    "destination": dest,
                    "price_per_night_inr": int(round(base_price, -2)),
                    "rating": round(float(np.clip(base_rating, 2.8, 5.0)), 2),
                    "review_count": review_count,
                    "distance_to_center_km": distance_km,
                    "star_category": stars,
                    "facilities": "|".join(chosen_fac),
                }
            )

            # Generate 15 reviews per hotel matching hotel's quality profile
            pos_prob = np.clip((base_rating - 2.8) / 2.2, 0.35, 0.88)
            for _ in range(15):
                roll = rng.random()
                if roll < pos_prob:
                    text = str(rng.choice(POSITIVE_TEMPLATES))
                    r_score = int(rng.choice([4, 5, 5]))
                elif roll < pos_prob + 0.22:
                    text = str(rng.choice(MIXED_TEMPLATES))
                    r_score = int(rng.choice([3, 3, 4]))
                else:
                    text = str(rng.choice(NEGATIVE_TEMPLATES))
                    r_score = int(rng.choice([1, 2, 2]))

                r_date = pd.Timestamp(rng.choice(review_dates)).strftime("%Y-%m-%d")
                review_rows.append(
                    {
                        "hotel": name,
                        "review_text": text,
                        "rating": float(r_score),
                        "date": r_date,
                    }
                )

    hotels_df = pd.DataFrame(hotel_rows)
    reviews_df = pd.DataFrame(review_rows)

    # Inject small realistic imperfections for data_prep.py to clean & report
    hotels_df.loc[rng.random(len(hotels_df)) < 0.03, "distance_to_center_km"] = np.nan
    hotels_df.loc[rng.random(len(hotels_df)) < 0.02, "rating"] = np.nan
    reviews_df.loc[rng.random(len(reviews_df)) < 0.015, "rating"] = np.nan
    reviews_df.loc[rng.random(len(reviews_df)) < 0.005, "review_text"] = ""

    return hotels_df, reviews_df


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    visitors_df, revenue_df = generate_visitors_and_revenue(rng)
    costs_df = generate_destination_costs()
    hotels_df, reviews_df = generate_hotels_and_reviews(rng)

    visitors_df.to_csv(DATA_DIR / "tourism_visitors.csv", index=False)
    costs_df.to_csv(DATA_DIR / "destination_costs.csv", index=False)
    hotels_df.to_csv(DATA_DIR / "hotels.csv", index=False)
    reviews_df.to_csv(DATA_DIR / "reviews.csv", index=False)
    revenue_df.to_csv(DATA_DIR / "revenue.csv", index=False)

    print(f"Generated sample datasets in {DATA_DIR}:")
    print(f"  tourism_visitors.csv : {len(visitors_df)} rows")
    print(f"  destination_costs.csv: {len(costs_df)} rows")
    print(f"  hotels.csv           : {len(hotels_df)} rows")
    print(f"  reviews.csv          : {len(reviews_df)} rows")
    print(f"  revenue.csv          : {len(revenue_df)} rows")


if __name__ == "__main__":
    main()
