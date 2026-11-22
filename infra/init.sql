CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE SCHEMA IF NOT EXISTS industrial;
CREATE TABLE IF NOT EXISTS industrial.deliveries (
    delivery_id bigserial PRIMARY KEY,
    received_at timestamptz NOT NULL,
    source text NOT NULL,
    source_point text NOT NULL,
    payload bytea NOT NULL,
    status text NOT NULL,
    reason text
);
CREATE TABLE IF NOT EXISTS industrial.events (
    scenario_id text NOT NULL,
    event_id text NOT NULL,
    payload_hash text NOT NULL,
    PRIMARY KEY (scenario_id, event_id)
);
CREATE TABLE IF NOT EXISTS industrial.measurements (
    scenario_id text NOT NULL, event_id text NOT NULL,
    equipment_id text NOT NULL, metric text NOT NULL,
    value double precision NOT NULL, unit text NOT NULL,
    source_timestamp timestamptz NOT NULL, received_at timestamptz NOT NULL,
    source text NOT NULL, source_point text NOT NULL,
    schema_version text NOT NULL, transform_version text NOT NULL,
    quality_flags jsonb NOT NULL, delivery_id bigint NOT NULL REFERENCES industrial.deliveries(delivery_id),
    FOREIGN KEY (scenario_id, event_id) REFERENCES industrial.events(scenario_id, event_id),
    PRIMARY KEY (scenario_id, event_id, source_timestamp)
);
SELECT create_hypertable('industrial.measurements', by_range('source_timestamp'), if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS measurements_lookup ON industrial.measurements (scenario_id, equipment_id, metric, source_timestamp DESC);
