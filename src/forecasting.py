"""Seasonal tourism demand forecasting, backtesting, and revenue scenario modeling.

Forecasting uses Holt-Winters Exponential Smoothing (`statsmodels`) with an
automatic fallback to seasonal Ridge/Linear Regression (`scikit-learn`) when a
series is short or fails convergence. Scenario modeling applies price elasticity
and occupancy caps to compare Base, Optimistic, and Pessimistic outcomes.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from statsmodels.tsa.holtwinters import ExponentialSmoothing


@dataclass
class ForecastResult:
    """Container for backtest accuracy metrics and future demand predictions."""

    destination: str
    target_col: str
    model_used: str
    history_df: pd.DataFrame
    backtest_df: pd.DataFrame
    forecast_df: pd.DataFrame
    mae: float
    rmse: float
    mape: float


def _fit_predict_series(
    train_values: np.ndarray,
    steps: int,
    seasonal_periods: int = 12,
    prefer_model: str = "Holt-Winters",
) -> tuple[np.ndarray, str]:
    """Fit Holt-Winters or Seasonal Regression and forecast `steps` ahead."""
    n = len(train_values)

    if prefer_model == "Holt-Winters" and n >= 2 * seasonal_periods:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                hw_model = ExponentialSmoothing(
                    train_values,
                    trend="add",
                    seasonal="mul" if np.all(train_values > 0) else "add",
                    seasonal_periods=seasonal_periods,
                    initialization_method="estimated",
                ).fit(optimized=True)
                preds = np.asarray(hw_model.forecast(steps), dtype=float)
                if np.all(np.isfinite(preds)):
                    return np.clip(preds, 0.0, None), "Holt-Winters (Additive Trend, Seasonal)"
        except Exception:
            pass

    # Fallback / alternative: Linear trend + Fourier seasonal harmonics (sin/cos)
    t_train = np.arange(n, dtype=float)
    t_future = np.arange(n, n + steps, dtype=float)

    def _design_matrix(t: np.ndarray) -> np.ndarray:
        cols = [t]
        for k in (1, 2):
            cols.append(np.sin(2.0 * np.pi * k * t / seasonal_periods))
            cols.append(np.cos(2.0 * np.pi * k * t / seasonal_periods))
        return np.column_stack(cols)

    reg = LinearRegression()
    reg.fit(_design_matrix(t_train), train_values)
    preds = reg.predict(_design_matrix(t_future))
    return np.clip(preds, 0.0, None), "Seasonal Regression (Trend + Harmonics)"


def run_demand_forecast(
    df: pd.DataFrame,
    destination: str,
    target_col: str = "demand_rooms",
    horizon_months: int = 12,
    test_months: int = 12,
    prefer_model: str = "Holt-Winters",
) -> ForecastResult:
    """Backtest on a trailing holdout window and forecast future monthly demand."""
    sub = (
        df[df["destination"] == destination]
        .sort_values("month")
        .reset_index(drop=True)
    )
    if sub.empty or target_col not in sub.columns:
        raise ValueError(f"No data available for destination='{destination}', target='{target_col}'")

    y = sub[target_col].astype(float).to_numpy()
    dates = pd.to_datetime(sub["month"])

    # Determine safe holdout window size
    holdout = min(test_months, max(3, len(y) // 5))
    if len(y) <= holdout + 12:
        holdout = max(3, len(y) // 4)

    y_train, y_test = y[:-holdout], y[-holdout:]
    test_dates = dates.iloc[-holdout:].reset_index(drop=True)

    bt_preds, model_label = _fit_predict_series(
        y_train, steps=holdout, prefer_model=prefer_model
    )

    errors = y_test - bt_preds
    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors ** 2)))
    non_zero = y_test > 0
    mape = (
        float(np.mean(np.abs(errors[non_zero] / y_test[non_zero])) * 100.0)
        if np.any(non_zero)
        else 0.0
    )

    backtest_df = pd.DataFrame(
        {
            "month": test_dates,
            "actual": y_test,
            "predicted": np.round(bt_preds, 1),
        }
    )

    # Fit on full history for future horizon
    future_preds, full_model_label = _fit_predict_series(
        y, steps=horizon_months, prefer_model=prefer_model
    )
    last_date = dates.iloc[-1]
    future_dates = pd.date_range(
        last_date + pd.offsets.MonthBegin(1), periods=horizon_months, freq="MS"
    )

    # Confidence interval grows with sqrt(step) based on backtest RMSE
    step_scale = np.sqrt(np.arange(1, horizon_months + 1, dtype=float))
    margin = 1.96 * rmse * (0.65 + 0.35 * step_scale / max(1.0, step_scale[-1]))

    forecast_df = pd.DataFrame(
        {
            "month": future_dates,
            "forecast": np.round(future_preds, 1),
            "lower_95": np.round(np.clip(future_preds - margin, 0.0, None), 1),
            "upper_95": np.round(future_preds + margin, 1),
        }
    )

    history_df = pd.DataFrame({"month": dates, "actual": y})

    return ForecastResult(
        destination=destination,
        target_col=target_col,
        model_used=full_model_label or model_label,
        history_df=history_df,
        backtest_df=backtest_df,
        forecast_df=forecast_df,
        mae=round(mae, 1),
        rmse=round(rmse, 1),
        mape=round(mape, 2),
    )


def simulate_revenue_scenarios(
    revenue_df: pd.DataFrame,
    destination: str,
    season: str = "Peak",
    price_change_pct: float = 0.0,
    elasticity: float = -0.6,
    occupancy_cap: float = 0.90,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare Base, Optimistic, and Pessimistic monthly revenue scenarios.

    Formula:
        Adjusted Price = Base ADR * (1 + price_change_pct / 100)
        Demand Multiplier = (1 + price_change_pct / 100) ** elasticity
        Effective Demand = min(Base Demand * Demand Multiplier, Max Capacity * Occupancy Cap)
        Estimated Revenue = Effective Demand * Adjusted Price

    Returns:
        (scenario_comparison_df, price_sensitivity_curve_df)
    """
    sub = revenue_df[revenue_df["destination"] == destination].copy()
    if sub.empty:
        return pd.DataFrame(), pd.DataFrame()

    if season != "All Seasons":
        seasonal_sub = sub[sub["season_type"] == season]
        if not seasonal_sub.empty:
            sub = seasonal_sub

    # Use recent 24 months (or available slice) for current baseline
    recent = sub.sort_values("month").tail(12)
    base_adr = float(recent["avg_price_inr"].mean())
    base_demand = float(recent["demand_rooms"].mean())
    base_occ = float(recent["occupancy_rate"].mean())
    # Infer monthly room capacity from observed demand / occupancy
    inferred_capacity_room_nights = max(base_demand, base_demand / max(base_occ, 0.1))
    max_allowed_demand = inferred_capacity_room_nights * occupancy_cap

    def _eval_case(
        case_name: str,
        p_pct: float,
        elast: float,
        demand_shock: float,
    ) -> dict[str, Any]:
        price_factor = max(0.25, 1.0 + p_pct / 100.0)
        adj_price = base_adr * price_factor
        raw_demand = base_demand * demand_shock * (price_factor ** elast)
        eff_demand = min(raw_demand, max_allowed_demand)
        est_occupancy = min(1.0, eff_demand / inferred_capacity_room_nights)
        est_revenue = eff_demand * adj_price
        base_revenue = base_demand * base_adr
        rev_delta_pct = ((est_revenue - base_revenue) / base_revenue * 100.0) if base_revenue > 0 else 0.0
        return {
            "Scenario": case_name,
            "Season": season,
            "Avg Room Price (INR)": round(adj_price, 0),
            "Projected Demand (Room-Nights)": int(round(eff_demand)),
            "Projected Occupancy (%)": round(est_occupancy * 100.0, 1),
            "Estimated Monthly Revenue (INR)": round(est_revenue, 0),
            "vs Current Baseline (%)": round(rev_delta_pct, 1),
        }

    scenarios = [
        _eval_case("Pessimistic", price_change_pct, elasticity * 1.25, 0.88),
        _eval_case("Base (Your Inputs)", price_change_pct, elasticity, 1.00),
        _eval_case("Optimistic", price_change_pct, elasticity * 0.75, 1.12),
    ]
    scenario_df = pd.DataFrame(scenarios)

    # Sensitivity curve across price changes from -30% to +40%
    pct_grid = np.arange(-30, 45, 5)
    curve_rows = []
    for pct in pct_grid:
        for label, elast_mult, shock in [
            ("Pessimistic", 1.25, 0.88),
            ("Base", 1.00, 1.00),
            ("Optimistic", 0.75, 1.12),
        ]:
            res = _eval_case(label, float(pct), elasticity * elast_mult, shock)
            curve_rows.append(
                {
                    "Price Change (%)": int(pct),
                    "Scenario": label,
                    "Estimated Revenue (INR)": res["Estimated Monthly Revenue (INR)"],
                    "Projected Demand": res["Projected Demand (Room-Nights)"],
                }
            )
    sensitivity_df = pd.DataFrame(curve_rows)
    return scenario_df, sensitivity_df
