"""Schema-validated data loading, pandas cleaning pipeline, and quality reporting.

All loaders read dynamically from `data/` CSVs using schema contracts rather than
hardcoded destination lists, so adding a new destination or dropping in real
open datasets (Kaggle, data.gov.in, UN Tourism) works without code changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INR_PER_USD = 84.0

# Schema contracts for each CSV file
REQUIRED_SCHEMAS: dict[str, set[str]] = {
    "tourism_visitors.csv": {
        "destination",
        "month",
        "domestic_visitors",
        "international_visitors",
    },
    "destination_costs.csv": {
        "destination",
        "country",
        "region_type",
        "transport_inr",
        "accom_budget_inr",
        "accom_midrange_inr",
        "accom_luxury_inr",
        "food_per_day_inr",
        "activities_per_day_inr",
    },
    "hotels.csv": {
        "name",
        "destination",
        "price_per_night_inr",
        "rating",
        "review_count",
        "distance_to_center_km",
        "star_category",
        "facilities",
    },
    "reviews.csv": {"hotel", "review_text", "rating", "date"},
    "revenue.csv": {
        "destination",
        "month",
        "avg_price_inr",
        "occupancy_rate",
        "demand_rooms",
        "revenue_inr",
    },
}


@dataclass
class TravelWiseData:
    """Container holding all cleaned DataFrames and the data-quality audit report."""

    visitors: pd.DataFrame
    costs: pd.DataFrame
    hotels: pd.DataFrame
    reviews: pd.DataFrame
    revenue: pd.DataFrame
    seasonality: pd.DataFrame
    quality_report: list[dict[str, Any]] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)

    @property
    def destinations(self) -> list[str]:
        """Sorted list of available destinations derived dynamically from cost & visitor tables."""
        dest_set = set(self.costs["destination"].dropna().unique()) & set(
            self.visitors["destination"].dropna().unique()
        )
        return sorted(dest_set)


def convert_currency(amount_inr: float, currency: str = "INR") -> float:
    """Convert an INR figure to the requested display currency ('INR' or 'USD')."""
    if pd.isna(amount_inr):
        return 0.0
    if currency.upper() == "USD":
        return float(amount_inr) / INR_PER_USD
    return float(amount_inr)


def currency_symbol(currency: str = "INR") -> str:
    """Return currency glyph for 'INR' or 'USD'."""
    return "$" if currency.upper() == "USD" else "₹"


def format_currency(amount_inr: float, currency: str = "INR", decimals: int = 0) -> str:
    """Format an INR amount cleanly in INR (₹) or USD ($)."""
    val = convert_currency(amount_inr, currency)
    sym = currency_symbol(currency)
    if decimals == 0:
        return f"{sym}{val:,.0f}"
    return f"{sym}{val:,.{decimals}f}"


def _validate_schema(df: pd.DataFrame, filename: str) -> None:
    """Raise a clear ValueError if required columns are missing from a CSV."""
    expected = REQUIRED_SCHEMAS[filename]
    missing = expected - set(df.columns)
    if missing:
        raise ValueError(
            f"Dataset '{filename}' is missing required columns: {sorted(missing)}"
        )


def _classify_season(index_value: float) -> str:
    """Classify a monthly seasonal index into Peak, Shoulder, or Off-Peak."""
    if index_value >= 1.12:
        return "Peak"
    if index_value <= 0.88:
        return "Off-Peak"
    return "Shoulder"


def _compute_seasonality_table(visitors_df: pd.DataFrame) -> pd.DataFrame:
    """Derive a per-destination, per-month seasonal index and label directly from visitor data."""
    monthly = (
        visitors_df.groupby(["destination", "month_num"], as_index=False)["total_visitors"]
        .mean()
        .rename(columns={"total_visitors": "avg_monthly_visitors"})
    )
    dest_avg = (
        monthly.groupby("destination", as_index=False)["avg_monthly_visitors"]
        .mean()
        .rename(columns={"avg_monthly_visitors": "dest_mean_visitors"})
    )
    season_df = monthly.merge(dest_avg, on="destination", how="left")
    season_df["seasonal_index"] = (
        season_df["avg_monthly_visitors"] / season_df["dest_mean_visitors"].replace(0, np.nan)
    ).fillna(1.0)
    season_df["season_type"] = season_df["seasonal_index"].apply(_classify_season)
    return season_df


def _clean_visitors(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean monthly visitor counts, remove duplicates, and derive calendar features."""
    raw_rows = len(raw_df)
    missing_before = int(raw_df.isna().sum().sum())

    df = raw_df.copy()
    df["destination"] = df["destination"].astype(str).str.strip()
    df["month"] = pd.to_datetime(df["month"], errors="coerce")
    df = df.dropna(subset=["destination", "month"])

    before_dedup = len(df)
    df = df.drop_duplicates(subset=["destination", "month"], keep="first")
    duplicates_removed = before_dedup - len(df)

    df = df.sort_values(["destination", "month"]).reset_index(drop=True)
    for col in ["domestic_visitors", "international_visitors"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        # Interpolate within each destination time series, then fallback to destination median
        df[col] = df.groupby("destination")[col].transform(
            lambda s: s.interpolate(method="linear", limit_direction="both")
        )
        df[col] = df[col].fillna(df.groupby("destination")[col].transform("median")).fillna(0)
        df[col] = df[col].clip(lower=0).round(0).astype(int)

    df["total_visitors"] = df["domestic_visitors"] + df["international_visitors"]
    df["year"] = df["month"].dt.year
    df["month_num"] = df["month"].dt.month
    df["month_name"] = df["month"].dt.strftime("%b")

    season_df = _compute_seasonality_table(df)
    df = df.merge(
        season_df[["destination", "month_num", "seasonal_index", "season_type"]],
        on=["destination", "month_num"],
        how="left",
    )

    missing_after = int(df.isna().sum().sum())
    report = {
        "dataset": "tourism_visitors.csv",
        "raw_rows": raw_rows,
        "clean_rows": len(df),
        "duplicates_removed": duplicates_removed,
        "missing_before": missing_before,
        "missing_after": missing_after,
        "destinations": int(df["destination"].nunique()),
        "date_range": f"{df['month'].min():%Y-%m} to {df['month'].max():%Y-%m}",
        "actions_taken": (
            "Trimmed text, parsed dates, deduplicated (destination, month), "
            "interpolated missing visitor counts per destination, derived seasonal index."
        ),
    }
    return df, report


def _clean_costs(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean baseline destination cost table."""
    raw_rows = len(raw_df)
    missing_before = int(raw_df.isna().sum().sum())

    df = raw_df.copy()
    for col in ["destination", "country", "region_type"]:
        df[col] = df[col].astype(str).str.strip()

    before_dedup = len(df)
    df = df.drop_duplicates(subset=["destination"], keep="first").reset_index(drop=True)
    duplicates_removed = before_dedup - len(df)

    num_cols = [
        "transport_inr",
        "accom_budget_inr",
        "accom_midrange_inr",
        "accom_luxury_inr",
        "food_per_day_inr",
        "activities_per_day_inr",
    ]
    for col in num_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        df[col] = df[col].fillna(df[col].median()).clip(lower=0)

    report = {
        "dataset": "destination_costs.csv",
        "raw_rows": raw_rows,
        "clean_rows": len(df),
        "duplicates_removed": duplicates_removed,
        "missing_before": missing_before,
        "missing_after": int(df.isna().sum().sum()),
        "destinations": int(df["destination"].nunique()),
        "date_range": "Static baseline (INR)",
        "actions_taken": "Standardized labels, deduplicated destinations, coerced numeric cost columns.",
    }
    return df, report


def _clean_hotels(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean hotel listings, impute missing ratings/distances, and parse facilities."""
    raw_rows = len(raw_df)
    missing_before = int(raw_df.isna().sum().sum())

    df = raw_df.copy()
    df["name"] = df["name"].astype(str).str.strip()
    df["destination"] = df["destination"].astype(str).str.strip()

    before_dedup = len(df)
    df = df.drop_duplicates(subset=["name", "destination"], keep="first").reset_index(drop=True)
    duplicates_removed = before_dedup - len(df)

    df["price_per_night_inr"] = pd.to_numeric(df["price_per_night_inr"], errors="coerce")
    df["price_per_night_inr"] = df["price_per_night_inr"].fillna(
        df.groupby("destination")["price_per_night_inr"].transform("median")
    ).fillna(df["price_per_night_inr"].median())

    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    df["rating"] = (
        df["rating"]
        .fillna(df.groupby("destination")["rating"].transform("median"))
        .fillna(df["rating"].median())
        .clip(1.0, 5.0)
        .round(2)
    )

    df["distance_to_center_km"] = pd.to_numeric(df["distance_to_center_km"], errors="coerce")
    df["distance_to_center_km"] = (
        df["distance_to_center_km"]
        .fillna(df.groupby("destination")["distance_to_center_km"].transform("median"))
        .fillna(df["distance_to_center_km"].median())
        .clip(lower=0.1)
        .round(1)
    )

    df["review_count"] = (
        pd.to_numeric(df["review_count"], errors="coerce").fillna(0).clip(lower=0).astype(int)
    )
    df["star_category"] = (
        pd.to_numeric(df["star_category"], errors="coerce").fillna(3).clip(1, 5).astype(int)
    )

    df["facilities"] = df["facilities"].fillna("").astype(str)
    df["facilities_list"] = df["facilities"].apply(
        lambda s: sorted({item.strip() for item in s.replace(",", "|").split("|") if item.strip()})
    )
    df["facilities"] = df["facilities_list"].apply(lambda items: " | ".join(items))
    df["facility_count"] = df["facilities_list"].apply(len)

    report = {
        "dataset": "hotels.csv",
        "raw_rows": raw_rows,
        "clean_rows": len(df),
        "duplicates_removed": duplicates_removed,
        "missing_before": missing_before,
        "missing_after": int(df.drop(columns=["facilities_list"]).isna().sum().sum()),
        "destinations": int(df["destination"].nunique()),
        "date_range": "Current listings",
        "actions_taken": (
            "Imputed missing distances & ratings with destination medians, normalized "
            "pipe-delimited facilities into clean lists, bounded ratings [1, 5]."
        ),
    }
    return df, report


def _clean_reviews(
    raw_df: pd.DataFrame, hotels_df: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean review text, impute missing ratings, and join destination from hotels."""
    raw_rows = len(raw_df)
    missing_before = int(raw_df.isna().sum().sum())

    df = raw_df.copy()
    df["hotel"] = df["hotel"].astype(str).str.strip()
    df["review_text"] = df["review_text"].fillna("").astype(str).str.strip()
    df = df[df["review_text"].str.len() > 0].copy()

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])

    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    hotel_rating_map = hotels_df.set_index("name")["rating"].to_dict()
    df["rating"] = df["rating"].fillna(df["hotel"].map(hotel_rating_map)).fillna(
        df["rating"].median()
    )
    df["rating"] = df["rating"].clip(1.0, 5.0).round(1)

    # Relational join: enrich reviews with destination from hotels table
    hotel_dest_map = hotels_df[["name", "destination"]].drop_duplicates("name")
    df = df.merge(hotel_dest_map, left_on="hotel", right_on="name", how="left")
    df = df.drop(columns=["name"])
    df["destination"] = df["destination"].fillna("Unknown")
    df["year_month"] = df["date"].dt.to_period("M").dt.to_timestamp()

    df = df.sort_values("date").reset_index(drop=True)

    report = {
        "dataset": "reviews.csv",
        "raw_rows": raw_rows,
        "clean_rows": len(df),
        "duplicates_removed": 0,
        "missing_before": missing_before,
        "missing_after": int(df.isna().sum().sum()),
        "destinations": int(df["destination"].nunique()),
        "date_range": f"{df['date'].min():%Y-%m-%d} to {df['date'].max():%Y-%m-%d}",
        "actions_taken": (
            "Dropped empty review texts, parsed dates, imputed missing ratings from "
            "property averages, and joined destination via hotels.csv."
        ),
    }
    return df, report


def _clean_revenue(
    raw_df: pd.DataFrame, visitors_df: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean monthly revenue & occupancy metrics and join total visitor volume."""
    raw_rows = len(raw_df)
    missing_before = int(raw_df.isna().sum().sum())

    df = raw_df.copy()
    df["destination"] = df["destination"].astype(str).str.strip()
    df["month"] = pd.to_datetime(df["month"], errors="coerce")
    df = df.dropna(subset=["destination", "month"])

    before_dedup = len(df)
    df = df.drop_duplicates(subset=["destination", "month"], keep="first")
    duplicates_removed = before_dedup - len(df)

    df = df.sort_values(["destination", "month"]).reset_index(drop=True)
    for col in ["avg_price_inr", "occupancy_rate", "demand_rooms", "revenue_inr"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    for col in ["avg_price_inr", "occupancy_rate", "demand_rooms"]:
        df[col] = df.groupby("destination")[col].transform(
            lambda s: s.interpolate(method="linear", limit_direction="both")
        )
        df[col] = df[col].fillna(df.groupby("destination")[col].transform("median"))

    df["occupancy_rate"] = df["occupancy_rate"].clip(0.05, 1.0)
    df["avg_price_inr"] = df["avg_price_inr"].clip(lower=100.0)
    df["demand_rooms"] = df["demand_rooms"].clip(lower=0).round(0).astype(int)
    # Recompute revenue consistently after cleaning price and demand
    df["revenue_inr"] = (df["demand_rooms"] * df["avg_price_inr"]).round(2)

    df = df.merge(
        visitors_df[
            ["destination", "month", "total_visitors", "seasonal_index", "season_type"]
        ],
        on=["destination", "month"],
        how="left",
    )
    df["seasonal_index"] = df["seasonal_index"].fillna(1.0)
    df["season_type"] = df["season_type"].fillna("Shoulder")

    report = {
        "dataset": "revenue.csv",
        "raw_rows": raw_rows,
        "clean_rows": len(df),
        "duplicates_removed": duplicates_removed,
        "missing_before": missing_before,
        "missing_after": int(df.isna().sum().sum()),
        "destinations": int(df["destination"].nunique()),
        "date_range": f"{df['month'].min():%Y-%m} to {df['month'].max():%Y-%m}",
        "actions_taken": (
            "Interpolated missing ADR & occupancy within destination, bounded occupancy "
            "to [0.05, 1.0], recalculated revenue = demand_rooms * avg_price_inr."
        ),
    }
    return df, report


def load_and_clean_data(data_dir: Path | str | None = None) -> TravelWiseData:
    """Load all five CSVs from `data_dir`, validate schemas, clean, and return TravelWiseData."""
    base_dir = Path(data_dir) if data_dir is not None else DEFAULT_DATA_DIR

    raw_frames: dict[str, pd.DataFrame] = {}
    for fname in REQUIRED_SCHEMAS:
        fpath = base_dir / fname
        if not fpath.exists():
            raise FileNotFoundError(
                f"Required data file not found: {fpath}. Run scripts/generate_data.py first."
            )
        frame = pd.read_csv(fpath)
        _validate_schema(frame, fname)
        raw_frames[fname] = frame

    visitors_df, r_vis = _clean_visitors(raw_frames["tourism_visitors.csv"])
    costs_df, r_cost = _clean_costs(raw_frames["destination_costs.csv"])
    hotels_df, r_hot = _clean_hotels(raw_frames["hotels.csv"])
    reviews_df, r_rev_txt = _clean_reviews(raw_frames["reviews.csv"], hotels_df)
    revenue_df, r_rev = _clean_revenue(raw_frames["revenue.csv"], visitors_df)
    seasonality_df = _compute_seasonality_table(visitors_df)

    assumptions = [
        f"Display currency conversion uses a fixed reference rate of 1 USD = ₹{INR_PER_USD:.0f} INR.",
        "Hotel accommodation budgets assume double-occupancy rooms: rooms = ceil(travelers / 2).",
        "Missing monthly visitor and ADR figures are linearly interpolated within each destination before falling back to destination medians.",
        "Season classifications are computed data-driven per destination: Peak (index >= 1.12), Shoulder (0.88 - 1.12), Off-Peak (<= 0.88).",
        "Sample datasets are synthetic (fixed seed = 42) and structured for drop-in replacement by real Kaggle, data.gov.in, or UN Tourism data.",
    ]

    return TravelWiseData(
        visitors=visitors_df,
        costs=costs_df,
        hotels=hotels_df,
        reviews=reviews_df,
        revenue=revenue_df,
        seasonality=seasonality_df,
        quality_report=[r_vis, r_cost, r_hot, r_rev_txt, r_rev],
        assumptions=assumptions,
    )


@st.cache_data(show_spinner="Loading and cleaning tourism datasets...")
def get_cached_data(data_dir_str: str | None = None) -> TravelWiseData:
    """Streamlit-cached wrapper around `load_and_clean_data`."""
    return load_and_clean_data(data_dir_str)
