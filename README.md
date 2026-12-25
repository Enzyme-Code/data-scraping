# Data Scraping (Weather & Air Quality)

[English](README.md) | [繁體中文](README.zh-TW.md)

A dedicated data ingestion engine for Taiwan weather forecasts (CWA) and real-time air quality observations (MOENV), built with a modular provider–pipeline architecture and isolated PostgreSQL schemas (`weather` & `air`).

## Directory Structure

- `cli/`: Entry points for scheduled runs (`cli/weather.py`, `cli/air.py`).
- `domain/core/`: Shared retry handler (`Handler`), `NonRetryableError`, and reusable HTTP session management.
- `domain/weather/`: CWA OpenData provider (`providers/`) and forecast pipelines (`general_36hour`, `three_days`, `one_week`, `township_sync.py`, `delete_expired_data.py`).
- `domain/air/`: MOENV OpenData API v2 provider (`providers/`) and observation pipelines (`general_air_pollution`, `delete_expired_data.py`).
- `storage/`: Abstract database factory and PostgreSQL connection-pool connector (`psycopg` v3).
- `sql/`: Version-controlled PostgreSQL DDL (`schema.sql` and optional legacy `compat_views.sql`).
- `script/`: Schema & master-data initializers (`init_schema.py`, `weather_location.py`, `air_location.py`) and end-to-end availability checker (`check_availability.py`).
- `utils/`: Shared Taipei timezone datetime parser (`date.py`), safe numeric/row parsers (`parsers.py`), and rotating logger (`logger.py`).
- `tests/`: Unit test suite (`pytest`).

## Getting Started

### Prerequisites
- **Python**: 3.12.10 (Recommended)
- **PostgreSQL**: 18+

### 1. Environment Setup
```bash
python -m venv .venv
```

**Windows**
```bash
.venv\Scripts\activate
```

**macOS / Linux**
```bash
source .venv/bin/activate
```

Install dependencies:
```bash
pip install -r requirements-dev.txt
```

### 2. Configuration & Database Schema
Copy `.env.example` to `.env` and fill in your PostgreSQL credentials and API keys (`CWA_API_KEY`, `AIR_API_KEY`).

Initialize the dedicated schemas (`weather` & `air`):
```bash
python -m script.init_schema
```
*(Optional: if legacy downstream queries still reference `info.*` or `air.general_air_pollution`, pass `--with-compat-views` to also apply `sql/compat_views.sql`, or apply the SQL files directly with `psql -h $PG_HOST -U $PG_USER -d $DATABASE -f sql/schema.sql`.)*

### 3. Initialize Master Data & Verify Availability
```bash
python -m script.weather_location
python -m script.air_location
python -m script.check_availability
```

### 4. Run Sync Pipelines
```bash
python -m cli.weather
python -m cli.air
```

### 5. Run Tests
```bash
pytest -v
```
