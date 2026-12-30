CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    credits_available INT NOT NULL DEFAULT 0 CHECK (credits_available >= 0),
    credits_reserved  INT NOT NULL DEFAULT 0 CHECK (credits_reserved >= 0)
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    idempotency_key TEXT NOT NULL,
    status TEXT NOT NULL,
    prompt TEXT NOT NULL,
    reserved_credits INT NOT NULL,
    result_url TEXT,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, idempotency_key)
);

INSERT INTO users (id, credits_available, credits_reserved) VALUES
    ('user-alice', 100, 0),
    ('user-bob', 50, 0)
ON CONFLICT (id) DO NOTHING;