-- Paragraphs the user wrote and names, to build letters from. They replace the one
-- reference letter, which becomes a block like the others.
CREATE TABLE letter_blocks (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    text TEXT NOT NULL,
    position INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX letter_blocks_name ON letter_blocks (user_id, lower(name));

INSERT INTO letter_blocks (user_id, name, text, position, updated_at)
SELECT user_id, 'Lettre de référence', text, 1, updated_at FROM letter_examples;

DROP TABLE letter_examples;
