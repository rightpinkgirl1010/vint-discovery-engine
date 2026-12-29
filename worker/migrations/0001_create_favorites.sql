CREATE TABLE IF NOT EXISTS favorites (
    item_id TEXT PRIMARY KEY NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS favorites_created_at
    ON favorites (created_at DESC);
