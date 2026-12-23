# Changelog

The hosted release's versions. Each is a `v*` tag on a `release/**` branch, published to
`ghcr.io/<owner>/jobingo` as `<version>` and `sha-<commit>` (`docs/release.md`).

## Unreleased

### Added

- **A letter workshop.** Keep your own paragraphs as named blocks on « Mon CV », pick them to
  compose a letter, edit and reorder them, add free paragraphs, then download the PDF. No
  model is needed. « Rédiger une lettre avec l'IA » still drafts three passages, which can
  now be edited, moved and removed like the others. The reference letter becomes a block,
  and existing letters open as before.
- **« Adapter à l'offre »** in the workshop: the model proposes a text for each paragraph, or
  for one, with its changes marked. Code refuses an invented figure or a text that drifts too
  far in length, and nothing changes until you accept.
- **The PDF beside an adapted CV can be switched off**, for the whole account. The choices
  then take the full width, no PDF is produced while editing, and the downloads stay. Each
  line has a « Copier » button.
- **Places accept their surroundings.** « Paris » now keeps an offer in Bagneux, and
  « Toulouse » one in Blagnac: a radius goes with the places, 30 km by default. A department
  or a region works too. The screen shows how each place is understood and what it covers.
  Existing scores become stale once, and can be redone from « Offres ».
- **The link to the original posting** in both tables and on both pages, whenever it is
  known, and a field to give it when pasting an offer.
- **An offer can be deleted with its application.** The confirmation lists what goes with
  it: the application, its adapted CVs, its letters and the sends still waiting, which are
  turned down.

### Fixed

- Keywords such as `3D`, `R&D`, `16mm` or `C#` are kept, in the form and in the text, and
  keywords separated by commas are read one by one. They used to be removed, or left in the
  experience's end date and printed on the CV. A CV already affected is repaired the next
  time it is saved. A keyword that cannot be read is now pointed out on its line.
- The company's name in the CV form no longer shows a scrollbar.

### Changed

- The writing tasks run on Claude Sonnet 5.6, at the same price per token, with adaptive
  thinking at low effort, to keep its cost down.

### Upgrading

- If the server sets `LLM_MODEL_WRITING`, change it to `claude-sonnet-5-6`, with
  `LLM_WRITING_THINKING=adaptive` and `LLM_WRITING_EFFORT=low`: this model refuses `off`.
- Back up the database first: migrations 0027 to 0030 run at startup, replace the reference
  letter with a block and turn each letter's passages into paragraphs. They cannot be undone.

## 0.3.1 — 2026-12-09

From an audit against the Vercel Web Interface Guidelines. Client only.

### Fixed

- The keyboard focus shows on every inline field of the CV and identity forms: tabbing
  into a field showed nothing.
- The Ysabeau and JetBrains Mono fonts are bundled with the app. They were declared but
  never loaded, so each system showed its own fallback.
- Every screen has one `<main>` landmark, reached by an « Aller au contenu » link that the
  first Tab shows, and the login's title is its `h1`.
- The offer and objectives save buttons stay on: a click on a form with a problem shows
  the message under the field at fault and puts the keyboard on it. Password managers no
  longer offer logins in the app's fields.
- Durations on « Suivi de l'IA » are formatted with `Intl`, as its other figures.
- The binder stays light in a dark system theme, scrollbars, lists and date pickers
  included, and taps on links and buttons act at once, without the double-tap zoom delay.

### Upgrading

- No migration, no new setting.

## 0.3.0 — 2026-12-03

### Added

- **« Suivi de l'IA » for named accounts**: `OBSERVABILITY_USERS` lists, by username, the
  accounts that see it. They see every account's usage, calls and log, each row with its
  account's name, and a « Par compte » table on the usage. The other accounts do not see
  the page, and its routes refuse them. Unset, each account sees its own calls, as before.

### Fixed

- On « Objectifs », a criterion's fields no longer overlap: the name ran over the
  description, and the weight slider under the remove button.
- The empty « Mon CV » binder's tabs no longer overlap when the browser draws a wider font.

### Upgrading

- Set `OBSERVABILITY_USERS` in the server's settings to the administrator's account. Left
  out, every account sees its own calls on « Suivi de l'IA ».
- No migration.

## 0.2.0 — 2026-12-03

From the first testers' remarks.

### Added

- **Offers dropped as files** on the Offres screen: `.txt`, `.md`, `.docx`, `.odt`, `.pdf`,
  and `.doc` through antiword, marked experimental. The text lands in the paste field, for
  the user to read before the extraction. The kind is read from the bytes, with size limits
  and a zip bomb guard.
- **Offers can be corrected and deleted.** A correction marks the offer's score stale; an
  offer an application follows cannot be deleted.
- **A reference letter** on « Mon CV »: `draft_letter` (prompt v5) takes its tone and form,
  never its facts, and code refuses any passage copied from it.
- **The user's own scoring criteria**, one to six, from presets per profile (development,
  generalist, sales, care and social work, internship), each with a weight. `score_offer`
  v3 rates them and leaves a criterion the offer says nothing about unrated: rank
  correlation 0.953, against 0.948 for v1.
- **Unsaved input is kept when the user changes screens**, in every form, and put back on
  return with a way to go back to the saved version. It stays in the tab's memory only, and
  is forgotten on logout.
- **Keywords of several words**: in the form, keywords are bubbles that a comma closes; in
  the text format, `#"gestion de projet"`. The objectives' lists (places, excluded keywords
  and companies) are bubbles too.

### Changed

- The minimum salary filter accepts 0 €, for internships.

### Fixed

- In the CV form, long texts no longer run out of their cards: a long word widened the
  page on a phone, long company names and roles were cut off, and on a tablet the card tabs
  went past the cards.

### Upgrading

- Migrations 0024 to 0026 run at startup. 0026 turns the three fixed weights into criteria
  (Mission, Stack technique, Culture, with their weights) and drops the old columns: back up
  the database first, as it cannot be undone.
- The image now installs antiword.

## 0.1.0 — 2026-11-22

The first private hosted release: accounts created from the command line, a password login
with a session cookie, each account isolated, mail off with `MAIL_ENABLED=false`, cost caps
shared by all accounts, the release image and its smoke test.
