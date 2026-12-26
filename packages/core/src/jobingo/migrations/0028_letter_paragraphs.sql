-- A letter is an ordered list of paragraphs the user composes, no longer three fixed
-- slots. A passage the model wrote keeps its slot's name as its id, which ties it to
-- `proposal`. A letter composed by hand has no proposal.
ALTER TABLE letters ADD COLUMN paragraphs JSONB NOT NULL DEFAULT '[]';

UPDATE letters SET paragraphs = (
    SELECT jsonb_agg(
        jsonb_build_object('id', s.slot, 'name', s.name, 'text', COALESCE(texts ->> s.slot, ''))
        ORDER BY s.rank
    )
    FROM (VALUES
        (1, 'accroche', 'Accroche'),
        (2, 'adequation', 'Adéquation'),
        (3, 'motivation', 'Motivation')
    ) AS s (rank, slot, name)
);

ALTER TABLE letters ALTER COLUMN paragraphs DROP DEFAULT;
ALTER TABLE letters DROP COLUMN texts;
ALTER TABLE letters ALTER COLUMN proposal DROP NOT NULL;
