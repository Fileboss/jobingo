-- A password login. An account without a hash cannot log in until its password is
-- set from the command line (`make account-password`).
ALTER TABLE users ADD COLUMN password_hash TEXT;

-- Only the token's SHA-256 is stored: a read of this table opens no session.
CREATE TABLE sessions (
    token_hash BYTEA PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX sessions_user ON sessions (user_id);

-- Failed logins by the name typed, known or not, to slow down guessing. A success
-- clears the name's failures.
CREATE TABLE login_failures (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username TEXT NOT NULL,
    failed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX login_failures_username ON login_failures (username, failed_at);
