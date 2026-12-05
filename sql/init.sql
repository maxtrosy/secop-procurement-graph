CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS analytics;
CREATE DATABASE airflow;
CREATE TABLE IF NOT EXISTS raw.load_audit (
  run_id text NOT NULL, dataset text NOT NULL, window_start timestamptz, window_end timestamptz,
  rows bigint NOT NULL DEFAULT 0, inserted bigint NOT NULL DEFAULT 0, updated bigint NOT NULL DEFAULT 0,
  status text NOT NULL, duration_seconds double precision, created_at timestamptz NOT NULL DEFAULT now()
);
