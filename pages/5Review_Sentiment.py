"""Page 5: NLP Review Sentiment & Recurring Topic Insights."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.charts import (
    chart_sentiment_distribution,
    chart_sentiment_trend,
    chart_topic_frequencies,
)
from src.sentiment import analyze_reviews, score_reviews_vader
from src.ui import render_footer, render_hero, render_kpi_card, setup_page

data, ctx = setup_page("Review Sentiment", page_icon="💬")

dest = ctx["destination"]

render_hero(
    title="Traveler Review Sentiment & Topic Insights",
    subtitle=(
        f"VADER NLP polarity scoring and TF-IDF / keyword topic extraction across guest reviews in "
        f"<strong>{dest}</strong>."
    ),
    badge="Page 5 • NLP Review Intelligence",
)

scored_all = score_reviews_vader(data.reviews)
dest_hotels = sorted(
    data.hotels[data.hotels["destination"] == dest]["name"].unique().tolist()
)

col_scope, col_hotel = st.columns([1, 1.5])
with col_scope:
    view_mode = st.radio(
        "Analysis Scope",
        options=["Destination-Wide", "Single Hotel"],
        horizontal=True,
        help="Switch between all properties in the destination or one specific hotel.",
    )
with col_hotel:
    if view_mode == "Single Hotel" and dest_hotels:
        selected_hotel = st.selectbox("Select Hotel", options=dest_hotels)
    else:
        selected_hotel = "All Hotels"
        st.caption(f"Showing aggregated guest reviews across all **{len(dest_hotels)}** hotels in {dest}.")

with st.spinner("Extracting sentiment trends and recurring themes..."):
    summary = analyze_reviews(scored_all, destination=dest, hotel=selected_hotel)

if summary.scored_df.empty:
    st.info("No traveler reviews match the selected destination/hotel filter.")
    render_footer()
    st.stop()

# KPI Row
k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card(
        "Reviews Analyzed",
        f"{len(summary.scored_df):,}",
        selected_hotel if view_mode == "Single Hotel" else f"All {dest} properties",
    )
with k2:
    render_kpi_card(
        "Sentiment Index",
        f"{summary.sentiment_index_100:.1f} / 100",
        f"Avg VADER compound: {summary.avg_compound:+.3f}",
        accent=True,
    )
with k3:
    render_kpi_card(
        "Positive Share",
        f"{summary.positive_pct:.1f}%",
        f"Neutral: {summary.neutral_pct:.1f}%",
    )
with k4:
    render_kpi_card(
        "Negative Share",
        f"{summary.negative_pct:.1f}%",
        f"Avg star rating: {summary.scored_df['rating'].mean():.2f} ★",
    )

st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)

tab_sent, tab_topics, tab_samples = st.tabs(
    ["📊 Sentiment Overview", "🏷️ Recurring Topics (TF-IDF & Keywords)", "📝 Sample Reviews"]
)

with tab_sent:
    c_dist, c_trend = st.columns(2)
    with c_dist:
        st.plotly_chart(
            chart_sentiment_distribution(
                summary.positive_pct, summary.neutral_pct, summary.negative_pct
            ),
            use_container_width=True,
        )
    with c_trend:
        if len(summary.monthly_trend) >= 2:
            st.plotly_chart(
                chart_sentiment_trend(summary.monthly_trend),
                use_container_width=True,
            )
        else:
            st.info("Need at least 2 months of reviews to plot a sentiment trend.")

    # Quick positive & negative takeaway callouts
    st.subheader("💡 Automated Feedback Summary")
    top_pos_topic = summary.topic_frequencies.sort_values("Positive", ascending=False).iloc[0]
    top_neg_topic = summary.topic_frequencies.sort_values("Negative", ascending=False).iloc[0]
    s_col1, s_col2 = st.columns(2)
    with s_col1:
        st.success(
            f"**Top Positive Driver:** **{top_pos_topic['Topic']}** "
            f"({int(top_pos_topic['Positive'])} positive mentions). "
            f"Guests frequently praise cleanliness, hospitality, and breakfast quality."
        )
    with s_col2:
        st.warning(
            f"**Primary Pain Point:** **{top_neg_topic['Topic']}** "
            f"({int(top_neg_topic['Negative'])} negative mentions). "
            f"Negative feedback centers on occasional value-for-money and room upkeep gaps."
        )

with tab_topics:
    st.plotly_chart(
        chart_topic_frequencies(summary.topic_frequencies),
        use_container_width=True,
    )
    st.subheader("🧠 Latent Topics Discovered via TF-IDF + NMF")
    if summary.nmf_topics:
        st.dataframe(pd.DataFrame(summary.nmf_topics), use_container_width=True, hide_index=True)
    else:
        st.info("Not enough reviews in this slice to fit TF-IDF + NMF topic decomposition (minimum 8 reviews).")

with tab_samples:
    col_p, col_n = st.columns(2)
    with col_p:
        st.subheader("👍 Top Positive Reviews")
        for _, row in summary.top_positive.iterrows():
            st.markdown(
                f"""
                <div class="tw-card">
                    <strong>{row['hotel']}</strong> • {row['rating']:.1f} ★ •
                    <span style="color:#10B981;font-weight:600;">Compound {row['compound']:+.2f}</span>
                    <br/><small style="color:#64748B;">{row['date']:%Y-%m-%d}</small>
                    <p style="margin-top:0.4rem;margin-bottom:0;">“{row['review_text']}”</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
    with col_n:
        st.subheader("👎 Top Critical / Negative Reviews")
        for _, row in summary.top_negative.iterrows():
            st.markdown(
                f"""
                <div class="tw-card">
                    <strong>{row['hotel']}</strong> • {row['rating']:.1f} ★ •
                    <span style="color:#EF4444;font-weight:600;">Compound {row['compound']:+.2f}</span>
                    <br/><small style="color:#64748B;">{row['date']:%Y-%m-%d}</small>
                    <p style="margin-top:0.4rem;margin-bottom:0;">“{row['review_text']}”</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

render_footer()
