"""Data for the nature-inspired analytics workspace."""
from functools import lru_cache
import json

from src.data_prep import load_and_clean_data
from src.hotels import DEFAULT_WEIGHTS, compute_value_scores, filter_hotels
from src.sentiment import analyze_reviews, score_reviews_vader
from src.forecasting import run_demand_forecast, simulate_revenue_scenarios

@lru_cache(maxsize=1)
def dataset():
    return load_and_clean_data()

def records(frame, columns=None):
    if columns is not None:
        frame = frame[columns]
    return json.loads(frame.to_json(orient="records", date_format="iso"))

def metadata():
    d = dataset()
    years = sorted(int(y) for y in d.visitors.year.unique())
    return {"destinations":d.destinations, "years":years,
            "weights":DEFAULT_WEIGHTS,
            "hotels":{name:sorted(d.hotels[d.hotels.destination == name].name.unique().tolist())
                      for name in d.destinations},
            "facilities":sorted({x for items in d.hotels.facilities_list for x in items})}

@lru_cache(maxsize=1)
def scored_reviews():
    return score_reviews_vader(dataset().reviews)

@lru_cache(maxsize=48)
def forecast(dest, target, model, horizon):
    d = dataset()
    df, col = (d.revenue, "demand_rooms") if target == "rooms" else (d.visitors, "total_visitors")
    return run_demand_forecast(df, dest, col, horizon_months=horizon, prefer_model=model)

def analytics(p):
    d = dataset()
    dest = str(p.get("destination", d.destinations[0]))
    if dest not in d.destinations:
        raise ValueError("Choose a destination with analytics data.")
    section = p.get("section", "trends")
    if section == "trends":
        selected = [x for x in p.get("compare", [dest]) if x in d.destinations] or [dest]
        segment = {"Total":"total_visitors","Domestic":"domestic_visitors",
                   "International":"international_visitors"}.get(p.get("segment"), "total_visitors")
        frame = d.visitors[d.visitors.destination.isin(selected)].copy()
        frame = frame[(frame.year >= int(p.get("from", frame.year.min()))) &
                      (frame.year <= int(p.get("to", frame.year.max())))].sort_values("month")
        focus = d.visitors[(d.visitors.destination == dest) &
                           (d.visitors.year >= int(p.get("from", d.visitors.year.min()))) &
                           (d.visitors.year <= int(p.get("to", d.visitors.year.max())))].sort_values("month")
        latest = focus.tail(12)
        total = int(latest[segment].sum())
        previous = int(focus.iloc[-24:-12][segment].sum())
        growth = round((total / previous - 1) * 100, 1) if previous else None
        seasonal = d.seasonality[d.seasonality.destination == dest].sort_values("month_num")
        return {"metrics":[["Last 12 months",total],["Year-on-year growth",growth],
                           ["Seasonal peak",", ".join(str(x) for x in seasonal[seasonal.season_type == "Peak"].month_num.tolist()) or "None"]],
                "series":records(frame, ["destination","month",segment]),
                "metric":segment, "seasonality":records(seasonal, ["month_num","seasonal_index","season_type"])}
    if section == "hotels":
        sub = d.hotels[d.hotels.destination == dest].copy()
        sub = filter_hotels(sub, min_rating=float(p.get("rating", 0)),
                            max_price_inr=float(p.get("price", sub.price_per_night_inr.max())),
                            max_distance_km=float(p.get("distance", 100)),
                            stars=[int(x) for x in p.get("stars", [1,2,3,4,5])],
                            required_facilities=p.get("facilities") or None)
        if not p.get("stars", [1,2,3,4,5]):
            sub = sub.iloc[0:0]
        weights = {k:max(0,min(100,float(v))) for k,v in p.get("weights", {}).items() if k in DEFAULT_WEIGHTS}
        scored = compute_value_scores(sub, weights or None)
        return {"rows":records(scored, ["name","price_per_night_inr","rating","distance_to_center_km",
                                       "review_count","star_category","facilities","value_score",
                                       "norm_rating","norm_price","norm_distance","norm_reviews","norm_facilities"]),
                "max_price":float(d.hotels[d.hotels.destination == dest].price_per_night_inr.max())}
    if section == "sentiment":
        hotel = p.get("hotel") or "All Hotels"
        summary = analyze_reviews(scored_reviews(), destination=dest, hotel=hotel)
        return {"metrics":[["Reviews",len(summary.scored_df)],["Sentiment index",summary.sentiment_index_100],
                           ["Positive",summary.positive_pct],["Negative",summary.negative_pct]],
                "distribution":[summary.positive_pct,summary.neutral_pct,summary.negative_pct],
                "monthly":records(summary.monthly_trend),
                "topics":records(summary.topic_frequencies), "themes":summary.nmf_topics,
                "reviews":records(summary.scored_df.sort_values("date",ascending=False).head(20),
                                  ["hotel","review_text","rating","sentiment_label","compound","date"])}
    if section == "forecast":
        target = "visitors" if p.get("target") == "visitors" else "rooms"
        model = "Seasonal Regression" if p.get("model") == "Seasonal Regression" else "Holt-Winters"
        horizon = max(6,min(24,int(p.get("horizon",12))))
        f = forecast(dest,target,model,horizon)
        return {"metrics":[["MAE",f.mae],["RMSE",f.rmse],["MAPE (%)",f.mape],
                           ["Average forecast",round(float(f.forecast_df.forecast.mean()))]],
                "model":f.model_used,"history":records(f.history_df),"backtest":records(f.backtest_df),
                "forecast":records(f.forecast_df)}
    if section == "revenue":
        season = p.get("season","All Seasons")
        if season not in ("Peak","Shoulder","Off-Peak","All Seasons"):
            raise ValueError("Choose a valid season.")
        table, curve = simulate_revenue_scenarios(d.revenue,dest,season,
            max(-25,min(40,float(p.get("price",5)))),
            max(-1.5,min(-0.1,float(p.get("elasticity",-0.6)))),
            max(0.6,min(0.98,float(p.get("cap",90))/100)))
        return {"rows":records(table),"curve":records(curve)}
    if section == "audit":
        return {"quality":d.quality_report,"assumptions":d.assumptions}
    raise ValueError("Unknown analytics section.")
