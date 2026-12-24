"""Hotel filtering and multi-criteria Value Score computation.

Implements a transparent, normalized weighted scoring model (0-100 scale)
using guest rating, nightly price, distance to center, review volume, and
available amenities so users can customize weights interactively.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


DEFAULT_WEIGHTS: dict[str, float] = {
    "rating": 0.35,
    "price": 0.30,
    "distance": 0.15,
    "reviews": 0.10,
    "facilities": 0.10,
}


def _min_max_normalize(series: pd.Series, invert: bool = False) -> pd.Series:
    """Scale a numeric series to [0, 1]; returns 0.5 for constant series."""
    if series.empty:
        return series
    s_min = float(series.min())
    s_max = float(series.max())
    if np.isclose(s_max, s_min):
        return pd.Series(0.5, index=series.index, dtype=float)
    scaled = (series - s_min) / (s_max - s_min)
    return 1.0 - scaled if invert else scaled


def filter_hotels(
    hotels_df: pd.DataFrame,
    destination: str | None = None,
    max_price_inr: float | None = None,
    min_price_inr: float | None = None,
    min_rating: float = 0.0,
    max_distance_km: float | None = None,
    stars: list[int] | None = None,
    required_facilities: list[str] | None = None,
) -> pd.DataFrame:
    """Filter hotel listings safely across any combination of criteria."""
    df = hotels_df.copy()
    if destination:
        df = df[df["destination"] == destination]
    if min_price_inr is not None:
        df = df[df["price_per_night_inr"] >= min_price_inr]
    if max_price_inr is not None:
        df = df[df["price_per_night_inr"] <= max_price_inr]
    if min_rating > 0:
        df = df[df["rating"] >= min_rating]
    if max_distance_km is not None:
        df = df[df["distance_to_center_km"] <= max_distance_km]
    if stars:
        df = df[df["star_category"].isin(stars)]
    if required_facilities:
        req_set = set(required_facilities)
        df = df[df["facilities_list"].apply(lambda facs: req_set.issubset(set(facs)))]
    return df.reset_index(drop=True)


def compute_value_scores(
    hotels_df: pd.DataFrame,
    weights: dict[str, float] | None = None,
) -> pd.DataFrame:
    """Compute a 0-100 Value Score and normalized sub-scores for each hotel."""
    if hotels_df.empty:
        out = hotels_df.copy()
        for col in [
            "norm_rating",
            "norm_price",
            "norm_distance",
            "norm_reviews",
            "norm_facilities",
            "value_score",
        ]:
            out[col] = pd.Series(dtype=float)
        return out

    w_raw = dict(DEFAULT_WEIGHTS)
    if weights:
        for k, v in weights.items():
            if k in w_raw:
                w_raw[k] = max(0.0, float(v))

    total_w = sum(w_raw.values())
    if total_w <= 0:
        w = {k: 1.0 / len(w_raw) for k in w_raw}
    else:
        w = {k: v / total_w for k, v in w_raw.items()}

    df = hotels_df.copy()
    df["norm_rating"] = _min_max_normalize(df["rating"], invert=False)
    df["norm_price"] = _min_max_normalize(df["price_per_night_inr"], invert=True)
    df["norm_distance"] = _min_max_normalize(df["distance_to_center_km"], invert=True)
    df["norm_reviews"] = _min_max_normalize(np.log1p(df["review_count"]), invert=False)
    df["norm_facilities"] = _min_max_normalize(df["facility_count"], invert=False)

    df["value_score"] = (
        100.0
        * (
            w["rating"] * df["norm_rating"]
            + w["price"] * df["norm_price"]
            + w["distance"] * df["norm_distance"]
            + w["reviews"] * df["norm_reviews"]
            + w["facilities"] * df["norm_facilities"]
        )
    ).round(1)

    return df.sort_values(["value_score", "rating"], ascending=[False, False]).reset_index(
        drop=True
    )
