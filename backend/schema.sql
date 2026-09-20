-- ROUTIQ Backend Database Schema
-- PostgreSQL + PostGIS
-- Lane 3 Backend
-- Review II

-- 1. Road nodes
CREATE TABLE road_nodes (
    node_id BIGINT PRIMARY KEY,
    geom GEOMETRY(Point, 4326) NOT NULL
);

-- 2. Road edges
CREATE TABLE road_edges (
    edge_id BIGINT PRIMARY KEY,
    from_node BIGINT REFERENCES road_nodes(node_id),
    to_node BIGINT REFERENCES road_nodes(node_id),
    geom GEOMETRY(LineString, 4326) NOT NULL,
    base_cost DOUBLE PRECISION NOT NULL,
    road_name TEXT
);

CREATE INDEX idx_road_edges_geom
ON road_edges USING GIST(geom);

-- 3. Traffic readings
CREATE TABLE traffic_readings (
    id BIGSERIAL PRIMARY KEY,
    edge_id BIGINT REFERENCES road_edges(edge_id),
    recorded_at TIMESTAMPTZ NOT NULL,
    travel_time_sec DOUBLE PRECISION,
    congestion_level SMALLINT
);

CREATE INDEX idx_traffic_edge_time
ON traffic_readings(edge_id, recorded_at DESC);

-- 4. Localities
CREATE TABLE localities (
    locality_id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    source TEXT NOT NULL,
    geom GEOMETRY(Polygon, 4326) NOT NULL
);

CREATE INDEX idx_localities_geom
ON localities USING GIST(geom);

-- 5. Incidents
CREATE TABLE incidents (
    incident_id BIGSERIAL PRIMARY KEY,
    locality_id INTEGER REFERENCES localities(locality_id),
    source_type TEXT NOT NULL,
    source_url TEXT,
    reported_at TIMESTAMPTZ NOT NULL,
    severity SMALLINT,
    geocode_confidence TEXT NOT NULL,
    raw_text_excerpt TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_incidents_locality_time
ON incidents(locality_id, reported_at DESC);

-- 6. Locality risk scores
CREATE TABLE locality_risk_scores (
    id BIGSERIAL PRIMARY KEY,
    locality_id INTEGER REFERENCES localities(locality_id),
    time_bucket TEXT NOT NULL,
    baseline_score DOUBLE PRECISION,
    overlay_score DOUBLE PRECISION,
    final_score DOUBLE PRECISION NOT NULL,
    confidence_tier TEXT NOT NULL,
    computed_at TIMESTAMPTZ NOT NULL,
    model_version TEXT NOT NULL
);

CREATE INDEX idx_risk_locality_bucket
ON locality_risk_scores(locality_id, time_bucket, computed_at DESC);

-- 7. Edge travel time cache
CREATE TABLE edge_travel_time_cache (
    edge_id BIGINT REFERENCES road_edges(edge_id),
    time_bucket TEXT NOT NULL,
    predicted_travel_time_sec DOUBLE PRECISION NOT NULL,
    source TEXT NOT NULL,
    computed_at TIMESTAMPTZ NOT NULL,
    model_version TEXT NOT NULL,
    PRIMARY KEY (edge_id, time_bucket)
);

-- 8. Edge risk cache
CREATE TABLE edge_risk_cache (
    edge_id BIGINT REFERENCES road_edges(edge_id),
    time_bucket TEXT NOT NULL,
    edge_risk DOUBLE PRECISION NOT NULL,
    computed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (edge_id, time_bucket)
);

-- 9. Police stations
CREATE TABLE police_stations (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    geom GEOMETRY(Point, 4326) NOT NULL
);