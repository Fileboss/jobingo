-- A cover letter the user wrote before, which the model reads for its tone and form
-- only: never a source of facts. One per account.
CREATE TABLE letter_examples (
    user_id BIGINT PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
