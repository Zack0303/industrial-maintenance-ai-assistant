-- Synthetic demonstration only; additive and repeatable, never deletes data.
CREATE TABLE IF NOT EXISTS industrial.investigations (
    investigation_id uuid PRIMARY KEY,
    report jsonb NOT NULL,
    report_hash text NOT NULL,
    review_status text NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending','accepted','modified','returned')),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS industrial.reviews (
    request_key text PRIMARY KEY,
    investigation_id uuid NOT NULL UNIQUE REFERENCES industrial.investigations(investigation_id),
    decision text NOT NULL CHECK (decision IN ('accepted','modified','returned')),
    reviewer text NOT NULL,
    note text NOT NULL,
    reviewed_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS industrial.mock_tasks (
    task_id uuid PRIMARY KEY,
    investigation_id uuid NOT NULL UNIQUE REFERENCES industrial.investigations(investigation_id),
    request_key text NOT NULL UNIQUE REFERENCES industrial.reviews(request_key),
    status text NOT NULL CHECK (status IN ('open','completed')),
    description text NOT NULL,
    result text,
    created_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz
);
