-- AIRAVAT-SURAKSHA initial SQLite schema (v1)

CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    node_id TEXT NOT NULL,
    observed_at REAL NOT NULL,
    time_quality TEXT NOT NULL,
    sensor_summary TEXT NOT NULL,
    image_ref TEXT,
    verification_status TEXT NOT NULL,
    verifier_id TEXT,
    model_version TEXT,
    location TEXT,
    location_source TEXT NOT NULL,
    sms_status TEXT NOT NULL,
    sms_attempts INTEGER NOT NULL,
    battery_state TEXT NOT NULL,
    firmware_version TEXT NOT NULL,
    closed INTEGER NOT NULL,
    review_deadline REAL,
    verified_at REAL,
    alerted_at REAL,
    closed_at REAL,
    evidence_hash TEXT,
    captured_at REAL,
    priority TEXT NOT NULL DEFAULT 'NORMAL',
    verification_method TEXT,
    is_simulation INTEGER NOT NULL DEFAULT 0,
    incident_count INTEGER NOT NULL DEFAULT 1,
    last_seen_at REAL,
    classifier_advisory TEXT
);

CREATE INDEX IF NOT EXISTS idx_events_observed_at ON events(observed_at DESC);
CREATE INDEX IF NOT EXISTS idx_events_status ON events(verification_status);

CREATE TABLE IF NOT EXISTS event_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL,
    timestamp REAL NOT NULL,
    from_status TEXT,
    to_status TEXT NOT NULL,
    actor TEXT NOT NULL,
    reason TEXT NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY(event_id) REFERENCES events(event_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_audit_event_id ON event_audit(event_id, id);

CREATE TABLE IF NOT EXISTS sms_alerts (
    alert_id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL,
    recipient TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_retry_at REAL NOT NULL DEFAULT 0.0,
    expires_at REAL,
    correlation_id TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    last_error TEXT,
    FOREIGN KEY(event_id) REFERENCES events(event_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_sms_alerts_status ON sms_alerts(status, next_retry_at);

CREATE TABLE IF NOT EXISTS node_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS node_health_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL,
    node_id TEXT NOT NULL,
    healthy INTEGER NOT NULL,
    battery_v REAL,
    battery_state TEXT NOT NULL,
    gsm_registered INTEGER,
    gsm_csq INTEGER,
    camera_ok INTEGER,
    is_simulation INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_health_ts ON node_health_samples(timestamp DESC);
