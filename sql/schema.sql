-- =============================================================================
-- Weather & Air Quality Dedicated Schema (PostgreSQL 18+)
--
-- Isolates weather and air quality data from legacy generic `ticker` / `info`
-- schemas into two dedicated domain schemas: `weather` and `air`.
-- All timestamps use TIMESTAMPTZ to eliminate timezone drift between pipelines,
-- purge jobs, and downstream APIs (e.g. AeroPulse).
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS weather;
CREATE SCHEMA IF NOT EXISTS air;

-- -----------------------------------------------------------------------------
-- Weather Schema
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS weather.locations (
    id              SERIAL PRIMARY KEY,
    geocode         VARCHAR(20) UNIQUE NOT NULL,
    county_name     VARCHAR(50) NOT NULL,
    township_name   VARCHAR(50) NOT NULL,
    longitude       DOUBLE PRECISION,
    latitude        DOUBLE PRECISION,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_weather_locations_county
    ON weather.locations (county_name);

CREATE TABLE IF NOT EXISTS weather.forecast_36hour (
    id                  BIGSERIAL PRIMARY KEY,
    county_name         VARCHAR(50) NOT NULL,
    start_time          TIMESTAMPTZ NOT NULL,
    end_time            TIMESTAMPTZ NOT NULL,
    wx_text             VARCHAR(100),
    pop                 SMALLINT,
    min_temp            SMALLINT,
    max_temp            SMALLINT,
    ci_text             VARCHAR(100),
    weather_description TEXT,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_forecast_36hour_county_start
        UNIQUE (county_name, start_time)
);

CREATE INDEX IF NOT EXISTS idx_forecast_36hour_end_time
    ON weather.forecast_36hour (end_time);

CREATE TABLE IF NOT EXISTS weather.forecast_three_days (
    id              BIGSERIAL PRIMARY KEY,
    location_id     INTEGER NOT NULL REFERENCES weather.locations(id) ON DELETE CASCADE,
    data_time       TIMESTAMPTZ NOT NULL,
    element_name    VARCHAR(100) NOT NULL,
    element_value   TEXT,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_forecast_three_days_loc_time_elem
        UNIQUE (location_id, data_time, element_name)
);

CREATE INDEX IF NOT EXISTS idx_forecast_three_days_data_time
    ON weather.forecast_three_days (data_time);

CREATE INDEX IF NOT EXISTS idx_forecast_three_days_loc_time
    ON weather.forecast_three_days (location_id, data_time);

CREATE TABLE IF NOT EXISTS weather.forecast_one_week (
    id              BIGSERIAL PRIMARY KEY,
    location_id     INTEGER NOT NULL REFERENCES weather.locations(id) ON DELETE CASCADE,
    start_time      TIMESTAMPTZ NOT NULL,
    end_time        TIMESTAMPTZ NOT NULL,
    element_name    VARCHAR(100) NOT NULL,
    element_value   TEXT,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_forecast_one_week_loc_time_elem
        UNIQUE (location_id, start_time, end_time, element_name)
);

CREATE INDEX IF NOT EXISTS idx_forecast_one_week_end_time
    ON weather.forecast_one_week (end_time);

CREATE INDEX IF NOT EXISTS idx_forecast_one_week_loc_time
    ON weather.forecast_one_week (location_id, start_time);

-- -----------------------------------------------------------------------------
-- Air Quality Schema
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS air.stations (
    site_id     INTEGER PRIMARY KEY,
    county      VARCHAR(50) NOT NULL,
    sitename    VARCHAR(100) NOT NULL,
    longitude   DOUBLE PRECISION,
    latitude    DOUBLE PRECISION,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_air_stations_county
    ON air.stations (county);

CREATE TABLE IF NOT EXISTS air.observations (
    id              BIGSERIAL PRIMARY KEY,
    site_id         INTEGER NOT NULL REFERENCES air.stations(site_id) ON DELETE CASCADE,
    publish_time    TIMESTAMPTZ NOT NULL,
    aqi             INTEGER,
    pollutant       VARCHAR(100),
    status          VARCHAR(50),
    so2             DOUBLE PRECISION,
    co              DOUBLE PRECISION,
    o3              DOUBLE PRECISION,
    o3_8hr          DOUBLE PRECISION,
    pm10            INTEGER,
    pm2_5           DOUBLE PRECISION,
    no2             DOUBLE PRECISION,
    nox             DOUBLE PRECISION,
    no              DOUBLE PRECISION,
    wind_speed      DOUBLE PRECISION,
    wind_direc      DOUBLE PRECISION,
    co_8hr          DOUBLE PRECISION,
    pm2_5_avg       DOUBLE PRECISION,
    pm10_avg        DOUBLE PRECISION,
    so2_avg         DOUBLE PRECISION,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_air_observations_site_publish
        UNIQUE (site_id, publish_time)
);

CREATE INDEX IF NOT EXISTS idx_air_observations_publish_time
    ON air.observations (publish_time);

CREATE INDEX IF NOT EXISTS idx_air_observations_site_publish_desc
    ON air.observations (site_id, publish_time DESC);
