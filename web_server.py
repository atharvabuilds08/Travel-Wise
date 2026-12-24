"""TravelWise responsive trip planner web application."""
import json
import os
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

import pandas as pd
from src.budget import ORIGINS, estimate_trip_budget, RAIL_SOURCE, RAIL_UPDATE
from src.analytics_web import analytics, metadata
from functools import lru_cache

@lru_cache(maxsize=1)
def plotly_script():
    from plotly.offline import get_plotlyjs
    return get_plotlyjs().encode("utf-8")

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
DATA = ROOT / "data"
CATALOG = pd.read_csv(DATA / "budget_destinations.csv").fillna("")
SIGHTS = pd.read_csv(DATA / "official_sightseeing.csv").fillna("")
EMPTY = pd.DataFrame()

PHOTOS = {
    "Goa":"beach", "Jaipur":"heritage", "Kerala":"backwaters", "Manali":"mountains",
    "Mumbai":"city", "Bali":"bali", "Dubai":"dubai", "Singapore":"singapore",
    "Agra":"heritage", "Varanasi":"heritage", "Udaipur":"heritage",
    "Leh":"mountains", "Amritsar":"heritage", "Rishikesh":"mountains",
    "Darjeeling":"mountains", "Mysuru":"heritage",
}
TAGS = {
    "Goa":"Coastal escape", "Jaipur":"Royal heritage", "Kerala":"Backwaters",
    "Manali":"Mountain retreat", "Mumbai":"City break", "Bali":"Tropical island",
    "Dubai":"City getaway", "Singapore":"Urban discovery", "Agra":"Historic city",
    "Varanasi":"River heritage", "Udaipur":"Lake city", "Leh":"High mountains",
    "Amritsar":"Heritage city", "Rishikesh":"Riverside retreat",
    "Darjeeling":"Tea hills", "Mysuru":"Palace city",
}

def catalog():
    return {
        "origins": ORIGINS,
        "destinations": [{
            "name": r.destination, "country": r.country,
            "photo": "/assets/" + PHOTOS[r.destination] + ".jpg",
            "tag": TAGS[r.destination], "guide": r.official_destination_source,
        } for r in CATALOG.itertuples()],
    }

def calculate(payload):
    origin = str(payload.get("origin", ""))
    dest = str(payload.get("destination", ""))
    style = str(payload.get("style", ""))
    travelers = int(payload.get("travelers", 0))
    nights = int(payload.get("nights", 0))
    start = date.fromisoformat(str(payload.get("date", "")))
    if origin not in ORIGINS or dest not in PHOTOS or style not in ("Budget", "Mid-range", "Rich"):
        raise ValueError("Choose a supported route and trip style.")
    if not 1 <= travelers <= 20 or not 1 <= nights <= 90:
        raise ValueError("Choose 1–20 travelers and 1–90 nights.")
    e = estimate_trip_budget(EMPTY, EMPTY, dest, start, start + timedelta(days=nights), travelers, style, origin)
    sights = [{"name": r.attraction, "url": r.source_url, "note": r.fee_note}
              for r in SIGHTS[SIGHTS.destination == dest].itertuples()]
    guide = CATALOG[CATALOG.destination == dest].iloc[0].official_destination_source
    return {
        "origin": origin, "destination": dest, "style": style, "travelers": travelers,
        "nights": nights, "date": start.isoformat(), "rooms": e.rooms,
        "total": round(e.total_inr), "per_person": round(e.per_person_inr),
        "low": round(e.low_inr), "high": round(e.high_inr),
        "mode": e.transport_mode, "transport_basis": e.transport_basis,
        "room_basis": e.room_basis, "transport_source": e.transport_source,
        "room_source": e.room_source, "guide": guide, "rail_source": RAIL_SOURCE,
        "rail_update": RAIL_UPDATE, "sights": sights,
        "photo": "/assets/" + PHOTOS[dest] + ".jpg",
        "breakdown": [
            {"name":"Return travel", "amount":round(e.intercity_inr), "detail":e.transport_mode},
            {"name":"Local transport", "amount":round(e.local_inr), "detail":f"{travelers} travelers · {nights+1} days"},
            {"name":"Accommodation", "amount":round(e.accommodation_inr), "detail":f"{e.rooms} rooms · {nights} nights"},
            {"name":"Food & dining", "amount":round(e.food_inr), "detail":f"{travelers} travelers · {nights+1} days"},
            {"name":"Sightseeing", "amount":round(e.activities_inr), "detail":"Daily planning allowance"},
        ],
    }

class Handler(BaseHTTPRequestHandler):
    def send_data(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, value):
        self.send_data(status, json.dumps(value).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path in ("/insights", "/insights/"):
            self.send_response(302)
            self.send_header("Location", "/analytics")
            self.end_headers()
            return
        if path == "/api/analytics/catalog":
            return self.send_json(200, metadata())
        if path == "/assets/plotly.js":
            return self.send_data(200, plotly_script(), "text/javascript; charset=utf-8")
        if path == "/analytics":
            return self.send_data(200, (WEB / "analytics.html").read_bytes(), "text/html; charset=utf-8")
        if path in ("/health", "/_stcore/health"):
            return self.send_data(200, b"ok", "text/plain")
        if path == "/api/catalog":
            return self.send_json(200, catalog())
        if path in ("/", "/Trip_Budget_Planner"):
            return self.send_data(200, (WEB / "index.html").read_bytes(), "text/html; charset=utf-8")
        if path in ("/assets/styles.css", "/assets/app.js", "/assets/analytics.css", "/assets/analytics.js"):
            filename = path.rsplit("/", 1)[-1]
            mime = "text/css" if filename.endswith(".css") else "text/javascript"
            return self.send_data(200, (WEB / filename).read_bytes(), mime + "; charset=utf-8")
        if path.startswith("/assets/"):
            filename = path.rsplit("/", 1)[-1]
            allowed = {name + ".jpg" for name in PHOTOS.values()} | {"forest.jpg"}
            if filename in allowed:
                return self.send_data(200, (WEB / filename).read_bytes(), "image/jpeg")
        self.send_json(404, {"error":"Page not found."})

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/estimate", "/api/analytics"):
            return self.send_json(404, {"error":"Page not found."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                raise ValueError("Invalid trip details.")
            payload = json.loads(self.rfile.read(length))
            self.send_json(200, analytics(payload) if path == "/api/analytics" else calculate(payload))
        except (ValueError, TypeError, KeyError) as exc:
            self.send_json(400, {"error":str(exc)})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "80"))), Handler).serve_forever()
