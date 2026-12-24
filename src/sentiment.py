"""NLP sentiment scoring and recurring topic extraction for traveler reviews.

Uses VADER (`vaderSentiment`) for fast, domain-robust sentiment classification
and combines domain topic keyword frequencies with TF-IDF + NMF latent topic
discovery via scikit-learn.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer


TOPIC_KEYWORDS: dict[str, list[str]] = {
    "Cleanliness": ["clean", "spotless", "hygiene", "housekeeping", "damp", "towels", "dirty"],
    "Location": ["location", "center", "near", "attractions", "reach", "sights", "view", "balcony"],
    "Staff & Service": ["staff", "hospitality", "reception", "front desk", "concierge", "check-in", "helpful", "prompt"],
    "Food & Breakfast": ["breakfast", "food", "dining", "restaurant", "buffet", "delicious", "spread"],
    "Price & Value": ["price", "value", "rupee", "overpriced", "steep", "worth"],
    "Amenities & WiFi": ["wifi", "pool", "amenities", "air conditioning", "facilities", "beds"],
    "Noise & Comfort": ["noise", "noisy", "peaceful", "quiet", "comfortable", "spacious", "dated"],
}


@dataclass
class SentimentSummary:
    """Aggregated NLP results for a filtered slice of traveler reviews."""

    scored_df: pd.DataFrame
    avg_compound: float
    sentiment_index_100: float
    positive_pct: float
    neutral_pct: float
    negative_pct: float
    monthly_trend: pd.DataFrame
    topic_frequencies: pd.DataFrame
    nmf_topics: list[dict[str, Any]]
    top_positive: pd.DataFrame
    top_negative: pd.DataFrame


def _classify_compound(score: float) -> str:
    """Convert VADER compound score [-1, 1] into categorical sentiment."""
    if score >= 0.05:
        return "Positive"
    if score <= -0.05:
        return "Negative"
    return "Neutral"


@st.cache_data(show_spinner="Scoring traveler reviews with VADER NLP...")
def score_reviews_vader(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Add VADER polarity scores and categorical sentiment labels to reviews."""
    if reviews_df.empty:
        out = reviews_df.copy()
        out["compound"] = pd.Series(dtype=float)
        out["sentiment_label"] = pd.Series(dtype=str)
        out["sentiment_score_100"] = pd.Series(dtype=float)
        return out

    analyzer = SentimentIntensityAnalyzer()
    df = reviews_df.copy()
    compounds = df["review_text"].astype(str).apply(
        lambda txt: analyzer.polarity_scores(txt)["compound"]
    )
    df["compound"] = compounds.round(4)
    df["sentiment_label"] = df["compound"].apply(_classify_compound)
    df["sentiment_score_100"] = ((df["compound"] + 1.0) * 50.0).round(1)
    return df


def extract_topic_frequencies(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Count recurring tourism themes across reviews by sentiment polarity."""
    if reviews_df.empty:
        return pd.DataFrame(columns=["Topic", "Mentions", "Positive", "Negative", "Share (%)"])

    texts = reviews_df["review_text"].astype(str).str.lower()
    labels = reviews_df["sentiment_label"] if "sentiment_label" in reviews_df.columns else pd.Series("Neutral", index=reviews_df.index)

    rows = []
    n_reviews = len(reviews_df)
    for topic, kws in TOPIC_KEYWORDS.items():
        mask = texts.apply(lambda t: any(kw in t for kw in kws))
        mentions = int(mask.sum())
        pos_cnt = int((mask & (labels == "Positive")).sum())
        neg_cnt = int((mask & (labels == "Negative")).sum())
        rows.append(
            {
                "Topic": topic,
                "Mentions": mentions,
                "Positive": pos_cnt,
                "Negative": neg_cnt,
                "Share (%)": round((mentions / n_reviews) * 100.0, 1) if n_reviews > 0 else 0.0,
            }
        )
    return pd.DataFrame(rows).sort_values("Mentions", ascending=False).reset_index(drop=True)


def discover_nmf_topics(
    reviews_df: pd.DataFrame, n_topics: int = 4, n_top_words: int = 5
) -> list[dict[str, Any]]:
    """Run TF-IDF + NMF to uncover top recurring latent keyword themes."""
    if len(reviews_df) < 8:
        return []

    texts = reviews_df["review_text"].astype(str).tolist()
    vectorizer = TfidfVectorizer(
        max_features=400,
        stop_words="english",
        ngram_range=(1, 2),
        min_df=2,
    )
    try:
        tfidf_matrix = vectorizer.fit_transform(texts)
    except ValueError:
        return []

    if tfidf_matrix.shape[1] < n_topics:
        return []

    k = min(n_topics, tfidf_matrix.shape[0], tfidf_matrix.shape[1])
    if k < 2:
        return []

    nmf = NMF(n_components=k, random_state=42, max_iter=300)
    doc_topics = nmf.fit_transform(tfidf_matrix)
    feature_names = vectorizer.get_feature_names_out()

    dominant = np.argmax(doc_topics, axis=1)
    topics: list[dict[str, Any]] = []
    for idx, comp in enumerate(nmf.components_):
        top_indices = comp.argsort()[: -n_top_words - 1 : -1]
        keywords = [str(feature_names[i]) for i in top_indices]
        topics.append(
            {
                "Topic ID": f"Theme {idx + 1}",
                "Top Keywords": ", ".join(keywords),
                "Matched Reviews": int((dominant == idx).sum()),
            }
        )
    return topics


def analyze_reviews(
    scored_reviews_df: pd.DataFrame,
    destination: str | None = None,
    hotel: str | None = None,
) -> SentimentSummary:
    """Filter pre-scored reviews and return full sentiment & topic analytics."""
    df = scored_reviews_df.copy()
    if destination:
        df = df[df["destination"] == destination]
    if hotel and hotel != "All Hotels":
        df = df[df["hotel"] == hotel]

    if df.empty:
        return SentimentSummary(
            scored_df=df,
            avg_compound=0.0,
            sentiment_index_100=50.0,
            positive_pct=0.0,
            neutral_pct=0.0,
            negative_pct=0.0,
            monthly_trend=pd.DataFrame(columns=["year_month", "avg_compound", "review_count"]),
            topic_frequencies=extract_topic_frequencies(df),
            nmf_topics=[],
            top_positive=df,
            top_negative=df,
        )

    total = len(df)
    avg_comp = float(df["compound"].mean())
    pos_pct = float((df["sentiment_label"] == "Positive").sum() / total * 100.0)
    neu_pct = float((df["sentiment_label"] == "Neutral").sum() / total * 100.0)
    neg_pct = float((df["sentiment_label"] == "Negative").sum() / total * 100.0)

    monthly = (
        df.groupby("year_month", as_index=False)
        .agg(avg_compound=("compound", "mean"), review_count=("compound", "count"))
        .sort_values("year_month")
    )
    monthly["sentiment_score_100"] = ((monthly["avg_compound"] + 1.0) * 50.0).round(1)

    topic_freq = extract_topic_frequencies(df)
    nmf_topics = discover_nmf_topics(df)

    top_pos = df.sort_values(["compound", "rating"], ascending=[False, False]).head(5)
    top_neg = df.sort_values(["compound", "rating"], ascending=[True, True]).head(5)

    return SentimentSummary(
        scored_df=df,
        avg_compound=round(avg_comp, 3),
        sentiment_index_100=round((avg_comp + 1.0) * 50.0, 1),
        positive_pct=round(pos_pct, 1),
        neutral_pct=round(neu_pct, 1),
        negative_pct=round(neg_pct, 1),
        monthly_trend=monthly,
        topic_frequencies=topic_freq,
        nmf_topics=nmf_topics,
        top_positive=top_pos,
        top_negative=top_neg,
    )
