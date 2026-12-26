-- The user writes their own scoring criteria instead of three fixed weights. Existing
-- objectives become the three former criteria, with their weights; a salary weight
-- stored before the two scores is dropped, as it was already ignored.
ALTER TABLE objectives ADD COLUMN criteria JSONB;
UPDATE objectives SET criteria = jsonb_build_array(
    jsonb_build_object('label', 'Mission', 'description', 'ce que le poste fait faire',
        'weight', COALESCE((weights ->> 'mission')::numeric, 1)),
    jsonb_build_object('label', 'Stack technique', 'description', 'les outils et langages',
        'weight', COALESCE((weights ->> 'stack')::numeric, 1)),
    jsonb_build_object('label', 'Culture', 'description', 'l''équipe et ses pratiques',
        'weight', COALESCE((weights ->> 'culture')::numeric, 1))
);
ALTER TABLE objectives ALTER COLUMN criteria SET NOT NULL;
ALTER TABLE objectives DROP COLUMN weights;

-- A score keeps the criteria it was computed with, each with its name, weight and
-- rating, so it explains itself once the objectives change. The salary rating, which
-- feeds the separate salary score, gets its own column.
ALTER TABLE offer_scores ADD COLUMN salary_rating REAL;
UPDATE offer_scores SET
    salary_rating = (criteria ->> 'salary')::real,
    criteria = jsonb_build_array(
        jsonb_build_object('label', 'Mission',
            'weight', COALESCE((weights ->> 'mission')::numeric, 1),
            'rating', (criteria ->> 'mission')::numeric),
        jsonb_build_object('label', 'Stack technique',
            'weight', COALESCE((weights ->> 'stack')::numeric, 1),
            'rating', (criteria ->> 'stack')::numeric),
        jsonb_build_object('label', 'Culture',
            'weight', COALESCE((weights ->> 'culture')::numeric, 1),
            'rating', (criteria ->> 'culture')::numeric)
    )
WHERE criteria IS NOT NULL;
ALTER TABLE offer_scores DROP COLUMN weights;
