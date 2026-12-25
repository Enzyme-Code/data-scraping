-- =============================================================================
-- Optional Compatibility Views for Legacy Downstream Consumers (e.g. AeroPulse)
--
-- Apply this ONLY if a downstream service still queries the legacy `info.*`
-- tables or `air.general_air_pollution` during migration. Remove these views
-- once downstream queries are updated to use `weather.locations`,
-- `air.stations`, and `air.observations`.
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS info;

CREATE OR REPLACE VIEW info.weather_location_info AS
SELECT
    id,
    geocode,
    county_name,
    township_name,
    longitude,
    latitude
FROM weather.locations;

CREATE OR REPLACE VIEW info.air_pollution_location AS
SELECT
    site_id AS siteid,
    county AS country,
    sitename,
    longitude,
    latitude
FROM air.stations;

CREATE OR REPLACE VIEW air.general_air_pollution AS
SELECT
    site_id,
    publish_time AS publishtime,
    aqi,
    pollutant,
    status,
    so2,
    co,
    o3,
    o3_8hr,
    pm10,
    pm2_5,
    no2,
    nox,
    no,
    wind_speed,
    wind_direc,
    co_8hr,
    pm2_5_avg,
    pm10_avg,
    so2_avg,
    updated_at AS update_at
FROM air.observations;
