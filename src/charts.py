"""Custom Plotly theme and reusable chart builders for TravelWise."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio

from src.data_prep import convert_currency, currency_symbol

# TravelWise Color Palette
TEAL_PRIMARY = "#0D7377"
TEAL_DARK = "#084C4F"
TEAL_LIGHT = "#14B8A6"
SUNSET_ORANGE = "#FF6B35"
AMBER_GOLD = "#F59E0B"
SLATE_TEXT = "#1E293B"
MUTED_TEXT = "#64748B"
GRID_COLOR = "#E2E8F0"
POSITIVE_GREEN = "#10B981"
NEGATIVE_RED = "#EF4444"

PALETTE = [
    TEAL_PRIMARY,
    SUNSET_ORANGE,
    "#2563EB",
    AMBER_GOLD,
    "#8B5CF6",
    TEAL_LIGHT,
    "#EC4899",
    "#059669",
]


def register_plotly_theme() -> str:
    """Register and activate a clean, cohesive Plotly template matching the app UI."""
    template = go.layout.Template(
        layout=go.Layout(
            font=dict(family="Inter, sans-serif", color=SLATE_TEXT, size=13),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="#FFFFFF",
            colorway=PALETTE,
            title=dict(
                font=dict(size=15, color=SLATE_TEXT),
                x=0.01,
                xanchor="left",
                y=0.96,
                yanchor="top",
            ),
            margin=dict(l=44, r=32, t=56, b=76),
            hovermode="x unified",
            legend=dict(
                orientation="h",
                yanchor="top",
                y=-0.20,
                xanchor="center",
                x=0.5,
                bgcolor="rgba(255,255,255,0.9)",
                font=dict(size=12),
            ),
            xaxis=dict(
                showgrid=True,
                gridcolor=GRID_COLOR,
                linecolor=GRID_COLOR,
                zeroline=False,
                automargin=True,
            ),
            yaxis=dict(
                showgrid=True,
                gridcolor=GRID_COLOR,
                linecolor=GRID_COLOR,
                zeroline=False,
                automargin=True,
            ),
        )
    )
    pio.templates["travelwise"] = template
    pio.templates.default = "travelwise"
    return "travelwise"


register_plotly_theme()


def style_figure(fig: go.Figure, height: int = 380) -> go.Figure:
    """Apply consistent layout styling and height to any Plotly figure."""
    fig.update_layout(template="travelwise", height=height)
    return fig


def chart_monthly_visitors(
    df: pd.DataFrame, visitor_col: str, title: str
) -> go.Figure:
    """Line chart of monthly visitor counts by destination."""
    fig = px.line(
        df,
        x="month",
        y=visitor_col,
        color="destination",
        title=title,
        labels={"month": "Month", visitor_col: "Visitors", "destination": "Destination"},
    )
    fig.update_traces(line=dict(width=2.4))
    single_series = df["destination"].nunique() <= 1
    fig.update_layout(showlegend=not single_series)
    return style_figure(fig, height=390)


def chart_yoy_growth(df: pd.DataFrame, destination: str) -> go.Figure:
    """Bar chart showing Year-over-Year visitor percentage change."""
    fig = px.bar(
        df,
        x="year",
        y="yoy_pct",
        title=f"{destination}: Year-over-Year Visitor Growth (%)",
        labels={"year": "Year", "yoy_pct": "YoY Change (%)"},
        text=df["yoy_pct"].apply(lambda v: f"{v:+.1f}%" if pd.notna(v) else ""),
    )
    colors = [POSITIVE_GREEN if (pd.notna(v) and v >= 0) else NEGATIVE_RED for v in df["yoy_pct"]]
    fig.update_traces(marker_color=colors, textposition="outside")
    fig.update_layout(hovermode="closest")
    return style_figure(fig, height=340)


def chart_seasonal_heatmap(df: pd.DataFrame, destination: str, visitor_col: str) -> go.Figure:
    """Month x Year heatmap of visitor intensity."""
    month_order = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    pivot = df.pivot_table(
        index="year", columns="month_name", values=visitor_col, aggfunc="sum"
    )
    cols = [m for m in month_order if m in pivot.columns]
    pivot = pivot[cols]

    fig = px.imshow(
        pivot,
        aspect="auto",
        color_continuous_scale=[[0.0, "#E0F2F1"], [0.5, TEAL_LIGHT], [1.0, TEAL_DARK]],
        title=f"{destination}: Seasonal Visitor Heatmap (Month × Year)",
        labels=dict(x="Month", y="Year", color="Visitors"),
        text_auto=".2s",
    )
    fig.update_layout(hovermode="closest")
    return style_figure(fig, height=360)


def chart_budget_donut(breakdown_df: pd.DataFrame, currency: str) -> go.Figure:
    """Donut chart of trip budget share by category."""
    vals = [convert_currency(v, currency) for v in breakdown_df["Estimated Cost (INR)"]]
    sym = currency_symbol(currency)
    fig = go.Figure(
        data=[
            go.Pie(
                labels=breakdown_df["Category"],
                values=vals,
                hole=0.55,
                marker=dict(colors=[TEAL_PRIMARY, SUNSET_ORANGE, "#2563EB", AMBER_GOLD]),
                textposition="inside",
                textinfo="percent",
                insidetextfont=dict(color="#FFFFFF", size=12),
                hovertemplate=f"%{{label}}<br>{sym}%{{value:,.0f}} (%{{percent}})<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title="Estimated Budget Share",
        hovermode="closest",
        margin=dict(l=20, r=20, t=56, b=72),
        legend=dict(orientation="h", yanchor="top", y=-0.08, xanchor="center", x=0.5),
    )
    return style_figure(fig, height=390)


def chart_budget_bar(breakdown_df: pd.DataFrame, currency: str) -> go.Figure:
    """Horizontal bar chart of estimated trip costs by category."""
    df = breakdown_df.copy()
    df["Cost"] = df["Estimated Cost (INR)"].apply(lambda v: convert_currency(v, currency))
    sym = currency_symbol(currency)
    fig = px.bar(
        df.sort_values("Cost"),
        x="Cost",
        y="Category",
        orientation="h",
        title=f"Category Cost Breakdown ({currency})",
        labels={"Cost": f"Estimated Cost ({sym})", "Category": ""},
        text=df.sort_values("Cost")["Cost"].apply(lambda v: f"{sym}{v:,.0f}"),
    )
    fig.update_traces(marker_color=TEAL_PRIMARY, textposition="outside", cliponaxis=False)
    fig.update_layout(hovermode="closest", margin=dict(l=44, r=56, t=56, b=48))
    return style_figure(fig, height=360)


def chart_destination_cost_comparison(
    comp_df: pd.DataFrame, selected_dest: str, currency: str
) -> go.Figure:
    """Bar chart comparing estimated total trip cost across all destinations."""
    df = comp_df.copy()
    df["Total"] = df["Total Estimate (INR)"].apply(lambda v: convert_currency(v, currency))
    sym = currency_symbol(currency)
    colors = [SUNSET_ORANGE if d == selected_dest else TEAL_PRIMARY for d in df["Destination"]]
    fig = go.Figure(
        data=[
            go.Bar(
                x=df["Destination"],
                y=df["Total"],
                marker_color=colors,
                text=[f"{sym}{v:,.0f}" for v in df["Total"]],
                textposition="outside",
                hovertemplate=f"%{{x}}<br>Total Estimate: {sym}%{{y:,.0f}}<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title=f"Destination Total Cost Comparison ({currency}, Selected Highlighted)",
        xaxis_title="Destination",
        yaxis_title=f"Estimated Total ({sym})",
        hovermode="closest",
    )
    return style_figure(fig, height=380)


def chart_hotel_scatter(hotels_df: pd.DataFrame, currency: str) -> go.Figure:
    """Price vs. Rating bubble scatter chart colored by Value Score."""
    df = hotels_df.copy()
    df["Price"] = df["price_per_night_inr"].apply(lambda v: convert_currency(v, currency))
    sym = currency_symbol(currency)
    fig = px.scatter(
        df,
        x="Price",
        y="rating",
        size="review_count",
        color="value_score",
        hover_name="name",
        hover_data={
            "star_category": True,
            "distance_to_center_km": True,
            "value_score": True,
            "Price": ":.0f",
            "rating": ":.2f",
        },
        color_continuous_scale=[[0.0, SUNSET_ORANGE], [0.5, AMBER_GOLD], [1.0, TEAL_PRIMARY]],
        title=f"Price vs. Guest Rating (Bubble = Review Count, Color = Value Score)",
        labels={
            "Price": f"Nightly Price ({sym})",
            "rating": "Guest Rating (out of 5)",
            "value_score": "Value Score",
        },
    )
    fig.update_layout(hovermode="closest")
    return style_figure(fig, height=420)


def chart_hotel_radar(selected_hotels_df: pd.DataFrame) -> go.Figure:
    """Radar chart comparing up to 3 hotels across 5 normalized value dimensions."""
    categories = ["Rating", "Affordability", "Central Location", "Review Volume", "Amenities"]
    fig = go.Figure()
    for idx, (_, row) in enumerate(selected_hotels_df.iterrows()):
        vals = [
            round(float(row["norm_rating"]) * 100, 1),
            round(float(row["norm_price"]) * 100, 1),
            round(float(row["norm_distance"]) * 100, 1),
            round(float(row["norm_reviews"]) * 100, 1),
            round(float(row["norm_facilities"]) * 100, 1),
        ]
        vals_closed = vals + [vals[0]]
        cats_closed = categories + [categories[0]]
        fig.add_trace(
            go.Scatterpolar(
                r=vals_closed,
                theta=cats_closed,
                fill="toself",
                name=row["name"],
                line=dict(color=PALETTE[idx % len(PALETTE)], width=2.2),
                opacity=0.65,
            )
        )
    fig.update_layout(
        title="Side-by-Side Value Profile (Normalized 0–100)",
        polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
        hovermode="closest",
        margin=dict(l=48, r=48, t=64, b=84),
        legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5),
    )
    return style_figure(fig, height=420)


def chart_sentiment_distribution(pos: float, neu: float, neg: float) -> go.Figure:
    """Donut chart of Positive / Neutral / Negative review shares."""
    fig = go.Figure(
        data=[
            go.Pie(
                labels=["Positive", "Neutral", "Negative"],
                values=[pos, neu, neg],
                hole=0.55,
                marker=dict(colors=[POSITIVE_GREEN, AMBER_GOLD, NEGATIVE_RED]),
                textposition="inside",
                textinfo="percent",
                insidetextfont=dict(color="#FFFFFF", size=12),
            )
        ]
    )
    fig.update_layout(
        title="Sentiment Breakdown",
        hovermode="closest",
        margin=dict(l=20, r=20, t=56, b=64),
        legend=dict(orientation="h", yanchor="top", y=-0.08, xanchor="center", x=0.5),
    )
    return style_figure(fig, height=360)


def chart_sentiment_trend(monthly_df: pd.DataFrame) -> go.Figure:
    """Monthly sentiment index (0-100) trend line."""
    fig = px.line(
        monthly_df,
        x="year_month",
        y="sentiment_score_100",
        markers=True,
        title="Traveler Sentiment Trend Over Time (0–100 Scale)",
        labels={"year_month": "Month", "sentiment_score_100": "Sentiment Index"},
    )
    fig.update_traces(line=dict(color=TEAL_PRIMARY, width=2.5))
    fig.update_yaxes(range=[0, 100])
    return style_figure(fig, height=340)


def chart_topic_frequencies(topic_df: pd.DataFrame) -> go.Figure:
    """Stacked horizontal bar chart of recurring topics split by sentiment."""
    df = topic_df.sort_values("Mentions", ascending=True)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=df["Topic"],
            x=df["Positive"],
            name="Positive Mentions",
            orientation="h",
            marker_color=POSITIVE_GREEN,
        )
    )
    fig.add_trace(
        go.Bar(
            y=df["Topic"],
            x=df["Mentions"] - df["Positive"] - df["Negative"],
            name="Neutral Mentions",
            orientation="h",
            marker_color=AMBER_GOLD,
        )
    )
    fig.add_trace(
        go.Bar(
            y=df["Topic"],
            x=df["Negative"],
            name="Negative Mentions",
            orientation="h",
            marker_color=NEGATIVE_RED,
        )
    )
    fig.update_layout(
        barmode="stack",
        title="Recurring Review Topics by Sentiment",
        xaxis_title="Number of Reviews Mentioning Topic",
        yaxis_title="",
        hovermode="closest",
    )
    return style_figure(fig, height=370)


def chart_demand_forecast(
    history_df: pd.DataFrame,
    backtest_df: pd.DataFrame,
    forecast_df: pd.DataFrame,
    destination: str,
    y_label: str = "Occupied Room-Nights",
) -> go.Figure:
    """Plot historical demand, backtest predictions, and future forecast with 95% CI."""
    fig = go.Figure()

    # Confidence interval ribbon
    fig.add_trace(
        go.Scatter(
            x=pd.concat([forecast_df["month"], forecast_df["month"][::-1]]),
            y=pd.concat([forecast_df["upper_95"], forecast_df["lower_95"][::-1]]),
            fill="toself",
            fillcolor="rgba(255, 107, 53, 0.16)",
            line=dict(color="rgba(255,255,255,0)"),
            name="95% Confidence Interval",
            hoverinfo="skip",
        )
    )

    fig.add_trace(
        go.Scatter(
            x=history_df["month"],
            y=history_df["actual"],
            name="Historical Actual",
            mode="lines",
            line=dict(color=TEAL_PRIMARY, width=2.4),
        )
    )

    fig.add_trace(
        go.Scatter(
            x=backtest_df["month"],
            y=backtest_df["predicted"],
            name="Backtest Prediction",
            mode="lines",
            line=dict(color="#2563EB", width=2.0, dash="dot"),
        )
    )

    fig.add_trace(
        go.Scatter(
            x=forecast_df["month"],
            y=forecast_df["forecast"],
            name="Forecast",
            mode="lines+markers",
            line=dict(color=SUNSET_ORANGE, width=2.6),
        )
    )

    fig.update_layout(
        title=f"{destination}: Seasonal Demand Forecast & Backtest",
        xaxis_title="Month",
        yaxis_title=y_label,
    )
    return style_figure(fig, height=420)


def chart_revenue_sensitivity(sensitivity_df: pd.DataFrame, currency: str) -> go.Figure:
    """Line chart of estimated monthly revenue across price change % by scenario."""
    df = sensitivity_df.copy()
    df["Revenue"] = df["Estimated Revenue (INR)"].apply(lambda v: convert_currency(v, currency))
    sym = currency_symbol(currency)
    color_map = {
        "Optimistic": POSITIVE_GREEN,
        "Base": TEAL_PRIMARY,
        "Pessimistic": SUNSET_ORANGE,
    }
    fig = px.line(
        df,
        x="Price Change (%)",
        y="Revenue",
        color="Scenario",
        color_discrete_map=color_map,
        markers=True,
        title=f"Price Sensitivity Analysis: Revenue vs. Price Change ({currency})",
        labels={"Revenue": f"Estimated Monthly Revenue ({sym})"},
    )
    return style_figure(fig, height=380)
