-- What the model last proposed for each paragraph of a letter, by paragraph id, with the
-- text it started from and what the checks said. Taken away once the user has decided.
ALTER TABLE letters ADD COLUMN adaptations JSONB NOT NULL DEFAULT '{}';
