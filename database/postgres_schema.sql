-- PostgreSQL : etat courant (un enregistrement par vehicule) et suivi des ingestions.
CREATE TABLE IF NOT EXISTS vehicles_current (
    bike_id         TEXT PRIMARY KEY,
    vehicle_type_id TEXT NOT NULL,
    lat             DOUBLE PRECISION NOT NULL,
    lon             DOUBLE PRECISION NOT NULL,
    battery_pct     DOUBLE PRECISION NOT NULL,
    range_km        DOUBLE PRECISION,
    is_disabled     BOOLEAN NOT NULL,
    is_reserved     BOOLEAN NOT NULL,
    available       BOOLEAN NOT NULL,
    battery_level   TEXT NOT NULL,
    last_reported   TIMESTAMPTZ,
    ingested_at     TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS weather_current (
    id               INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    temperature_c    DOUBLE PRECISION,
    humidity_pct     DOUBLE PRECISION,
    precipitation_mm DOUBLE PRECISION,
    wind_kmh         DOUBLE PRECISION,
    ingested_at      TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS ingestions (
    id          BIGSERIAL PRIMARY KEY,
    ingested_at TIMESTAMPTZ NOT NULL,
    vehicle_count INT NOT NULL
);
