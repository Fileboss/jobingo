-- The amounts are kept as the offer states them, with their period: internships and many
-- jobs state a month. Every salary stored so far is a yearly one.
ALTER TABLE offers ADD COLUMN salary_period TEXT NOT NULL DEFAULT 'an'
    CHECK (salary_period IN ('an', 'mois'));
