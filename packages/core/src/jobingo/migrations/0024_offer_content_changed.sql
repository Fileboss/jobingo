-- When an offer's content last changed after it was first stored: corrected by the user,
-- or completed by a second source. A score computed before that is stale.
ALTER TABLE offers ADD COLUMN content_changed_at TIMESTAMPTZ;
