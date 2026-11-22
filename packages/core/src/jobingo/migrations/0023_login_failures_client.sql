-- Failures also by the address they came from, so that someone guessing a name from
-- elsewhere does not lock its owner out.
ALTER TABLE login_failures ADD COLUMN client TEXT NOT NULL DEFAULT '';

CREATE INDEX login_failures_client ON login_failures (client, failed_at);
