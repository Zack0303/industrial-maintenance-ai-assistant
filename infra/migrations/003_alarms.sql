-- Synthetic local demo only; additive, repeatable, preserves existing records.
CREATE TABLE IF NOT EXISTS industrial.synthetic_alarms (
 alarm_id bigserial PRIMARY KEY,
 scenario_id text NOT NULL, equipment_id text NOT NULL, rule_version text NOT NULL,
 condition_status text NOT NULL CHECK (condition_status IN ('active','recovered')),
 review_status text NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending','acknowledged')),
 triggered_at timestamptz NOT NULL, recovered_at timestamptz,
 window_start timestamptz NOT NULL, window_end_exclusive timestamptz NOT NULL,
 evidence jsonb NOT NULL, acknowledged_by text, acknowledged_at timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_synthetic_alarm ON industrial.synthetic_alarms (scenario_id,equipment_id,rule_version) WHERE condition_status='active';
CREATE TABLE IF NOT EXISTS industrial.synthetic_monitor_status (
 equipment_id text PRIMARY KEY, status text NOT NULL, reason text, checked_at timestamptz NOT NULL,
 quality_findings jsonb NOT NULL DEFAULT '[]'::jsonb
);
