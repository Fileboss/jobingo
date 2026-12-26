-- Whether the PDF shows beside an adapted CV while it is edited: some users want only the
-- model's choices and rewrites. The account's own setting, for all its adapted CVs.
ALTER TABLE users ADD COLUMN cv_preview BOOLEAN NOT NULL DEFAULT true;
