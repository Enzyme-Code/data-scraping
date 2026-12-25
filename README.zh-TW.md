# Data Scraping（天氣與空氣品質專屬擷取系統）

[English](README.md) | [繁體中文](README.zh-TW.md)

專為台灣中央氣象署（CWA）天氣預報與環境部（MOENV）即時空氣品質監測打造的資料擷取引擎，採用模組化 provider–pipeline 架構，並使用獨立隔離的 PostgreSQL Schema（`weather` 與 `air`）。

## 目錄結構

- `cli/`：排程執行入口（`cli/weather.py`、`cli/air.py`）。
- `domain/core/`：共用指數退避重試引擎（`Handler`）、`NonRetryableError` 與可複用 HTTP `Session`。
- `domain/weather/`：中央氣象署（CWA）Provider 與預報同步 Pipeline（`general_36hour`、`three_days`、`one_week`、`township_sync.py`、`delete_expired_data.py`）。
- `domain/air/`：環境部（MOENV）API v2 Provider 與即時空品同步 Pipeline（`general_air_pollution`、`delete_expired_data.py`）。
- `storage/`：資料庫抽象工廠與 PostgreSQL 連線池實作（`psycopg` v3）。
- `sql/`：納入版控的資料庫 Schema DDL（`schema.sql` 與可選過渡視圖 `compat_views.sql`）。
- `script/`：資料庫 Schema 與地理／測站主檔初始化腳本（`init_schema.py`、`weather_location.py`、`air_location.py`）與端對端可用性檢查（`check_availability.py`）。
- `utils/`：台北時區時間解析（`date.py`）、數值安全轉型（`parsers.py`）與日誌工具（`logger.py`）。
- `tests/`：單元測試（`pytest`）。

## 快速開始

### 事前準備
- **Python 版本**：3.12.10（建議版本）
- **PostgreSQL**：18+

### 1. 建立與進入虛擬環境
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

安裝相依套件：
```bash
pip install -r requirements-dev.txt
```

### 2. 設定環境變數與建立資料庫 Schema
將 `.env.example` 複製為 `.env`，並填入 PostgreSQL 連線資訊與開放資料金鑰（`CWA_API_KEY`、`AIR_API_KEY`）。

套用天氣／空汙專屬 Schema：
```bash
python -m script.init_schema
```
*（選用：若下游服務如 AeroPulse 在遷移過渡期仍查詢舊表 `info.*` 或 `air.general_air_pollution`，可加上 `--with-compat-views` 一併套用 `sql/compat_views.sql`，或改用 `psql -h $PG_HOST -U $PG_USER -d $DATABASE -f sql/schema.sql` 直接執行 SQL 檔。）*

### 3. 初始化主檔與檢查資料可用性
```bash
python -m script.weather_location
python -m script.air_location
python -m script.check_availability
```

### 4. 執行同步排程
```bash
python -m cli.weather
python -m cli.air
```

### 5. 執行單元測試
```bash
pytest -v
```
