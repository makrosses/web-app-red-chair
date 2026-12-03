-- Отдельное состояние входа администратора с сохранением таблиц магазина.
CREATE TABLE IF NOT EXISTS admin_auth_state (
    id SMALLINT PRIMARY KEY CHECK (id = 1),
    credential_fingerprint TEXT NOT NULL,
    failures INTEGER NOT NULL DEFAULT 0 CHECK (failures >= 0),
    window_started BIGINT NOT NULL DEFAULT 0,
    blocked_until BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS admin_login_challenges (
    token_hash TEXT PRIMARY KEY,
    credential_fingerprint TEXT NOT NULL,
    code_hash TEXT NOT NULL,
    expires_at BIGINT NOT NULL
);

ALTER TABLE admin_login_challenges
    ADD COLUMN IF NOT EXISTS code_hash TEXT NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS admin_challenge_expiry
    ON admin_login_challenges (expires_at);

CREATE TABLE IF NOT EXISTS admin_sessions (
    token_hash TEXT PRIMARY KEY,
    credential_fingerprint TEXT NOT NULL,
    expires_at BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS admin_session_expiry
    ON admin_sessions (expires_at);
