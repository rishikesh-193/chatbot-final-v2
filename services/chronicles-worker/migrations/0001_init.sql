-- Migration 0001: MLRIT Chronicles D1 schema with strict 6-category enforcement & date semantics

CREATE TABLE IF NOT EXISTS articles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  link TEXT NOT NULL,
  canonical_url TEXT NOT NULL UNIQUE,
  fingerprint TEXT NOT NULL,
  summary TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL,
  category TEXT NOT NULL CHECK (
    category IN (
      'Institutional Awards',
      'Student Achievements',
      'Industry Partnerships',
      'Hackathons',
      'Academic Conferences',
      'Sports Achievements'
    )
  ),
  image_url TEXT,
  published_at TEXT NOT NULL,
  event_date TEXT,
  event_end_date TEXT,
  registration_deadline TEXT,
  collected_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  event_kind TEXT NOT NULL DEFAULT 'achievement' CHECK (
    event_kind IN ('achievement', 'upcoming_announcement')
  ),
  status TEXT NOT NULL DEFAULT 'published' CHECK (
    status IN ('published', 'review', 'archived', 'rejected')
  ),
  confidence REAL NOT NULL DEFAULT 0.85,
  needs_review INTEGER NOT NULL DEFAULT 0,
  rejection_reason TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_articles_status_published
  ON articles (status, published_at DESC);

CREATE INDEX IF NOT EXISTS idx_articles_fingerprint
  ON articles (fingerprint);

CREATE INDEX IF NOT EXISTS idx_articles_category
  ON articles (category, published_at DESC);

CREATE TABLE IF NOT EXISTS source_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL,
  source_id TEXT NOT NULL,
  source_label TEXT NOT NULL,
  ok INTEGER NOT NULL,
  http_status INTEGER,
  fetched_count INTEGER NOT NULL DEFAULT 0,
  accepted_count INTEGER NOT NULL DEFAULT 0,
  review_count INTEGER NOT NULL DEFAULT 0,
  rejected_count INTEGER NOT NULL DEFAULT 0,
  error_message TEXT,
  ran_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_source_runs_ran_at
  ON source_runs (ran_at DESC);

CREATE TABLE IF NOT EXISTS worker_telemetry (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  last_run_at TEXT,
  last_success_at TEXT,
  consecutive_failures INTEGER NOT NULL DEFAULT 0,
  last_duration_ms INTEGER NOT NULL DEFAULT 0,
  last_outbound_requests INTEGER NOT NULL DEFAULT 0,
  last_error TEXT
);

INSERT OR IGNORE INTO worker_telemetry (id, consecutive_failures, last_duration_ms, last_outbound_requests) VALUES (1, 0, 0, 0);
