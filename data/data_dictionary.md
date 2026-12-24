# TravelWise Data Dictionary

> **Note:** The CSV files bundled in `data/` are **synthetic sample data** generated reproducibly by `scripts/generate_data.py` (`SEED = 42`). All loaders in `src/data_prep.py` validate schemas rather than hardcoding destination names, so real datasets from **Kaggle**, **data.gov.in**, **Ministry of Tourism (India)**, or **UN Tourism** can be dropped in directly as long as they follow the column contracts below.

---

## 1. `tourism_visitors.csv`
Monthly domestic and international tourist arrivals by destination (2021-01 to 2026-12).

| Column | Type | Unit / Format | Description |
|---|---|---|---|
| `destination` | string | — | Destination name (e.g., `Goa`, `Bali`) |
| `month` | date | `YYYY-MM-DD` (month start) | Observation month |
| `domestic_visitors` | float / int | count | Estimated monthly domestic arrivals |
| `international_visitors` | float / int | count | Estimated monthly international arrivals |

---

## 2. `destination_costs.csv`
Baseline travel cost parameters per destination in Indian Rupees (`INR`).

| Column | Type | Unit / Format | Description |
|---|---|---|---|
| `destination` | string | — | Destination name (primary key) |
| `country` | string | — | Country name |
| `region_type` | string | — | Destination category tag (e.g., `Beach & Nightlife`) |
| `transport_inr` | float | INR / person | Estimated round-trip transit cost per traveler |
| `accom_budget_inr` | float | INR / room / night | Budget accommodation nightly rate (double-occupancy room) |
| `accom_midrange_inr` | float | INR / room / night | Mid-range accommodation nightly rate |
| `accom_luxury_inr` | float | INR / room / night | Luxury accommodation nightly rate |
| `food_per_day_inr` | float | INR / person / day | Baseline daily meals & beverages per traveler |
| `activities_per_day_inr` | float | INR / person / day | Baseline daily sightseeing, entry tickets & local tours |

---

## 3. `hotels.csv`
Property-level hotel listings per destination.

| Column | Type | Unit / Format | Description |
|---|---|---|---|
| `name` | string | — | Hotel property name |
| `destination` | string | — | Destination name |
| `price_per_night_inr` | float | INR / night | Typical nightly room tariff |
| `rating` | float | 1.0 – 5.0 | Average guest rating |
| `review_count` | int | count | Total guest reviews |
| `distance_to_center_km` | float | km | Distance from city/tourist center |
| `star_category` | int | 2 – 5 | Official / platform star tier |
| `facilities` | string | pipe-delimited (`\|`) | Available amenities (e.g., `WiFi\|Pool\|Breakfast`) |

---

## 4. `reviews.csv`
Guest review corpus linked to hotels in `hotels.csv`.

| Column | Type | Unit / Format | Description |
|---|---|---|---|
| `hotel` | string | — | Foreign key matching `hotels.name` |
| `review_text` | string | text | Unstructured traveler review text |
| `rating` | float | 1.0 – 5.0 | Individual guest rating |
| `date` | date | `YYYY-MM-DD` | Review submission date |

---

## 5. `revenue.csv`
Monthly destination accommodation market performance metrics (2021-01 to 2026-12).

| Column | Type | Unit / Format | Description |
|---|---|---|---|
| `destination` | string | — | Destination name |
| `month` | date | `YYYY-MM-DD` | Observation month |
| `avg_price_inr` | float | INR / room-night | Average Daily Rate (ADR) |
| `occupancy_rate` | float | 0.0 – 1.0 | Proportion of available rooms occupied |
| `demand_rooms` | int | room-nights | Total monthly occupied room-nights |
| `revenue_inr` | float | INR | Estimated monthly room revenue (`demand_rooms * avg_price_inr`) |
