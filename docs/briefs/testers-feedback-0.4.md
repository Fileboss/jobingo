# Testers' feedback, for the 0.4 release

What the first invited accounts reported after 0.3.1, cut into tickets. Each one can be taken alone, in its own session, as long as the tickets it depends on have landed.

## How to take a ticket

- Start from `feat/testers-feedback`, itself made from `release/accounts-login` at `v0.3.1` (the deployed branch, not `main`). One branch and one pull request per ticket, into `feat/testers-feedback`.
- One final pull request goes from `feat/testers-feedback`, which holds `release/accounts-login`, to `main` (ticket 12). Merging it releases 0.4.0.
- A migration takes the number reserved in its ticket, so that parallel branches do not collide.
- A bug ticket starts with the failing test, and completes the « Prevention » part of its lesson.
- Each ticket adds its lines to the « Unreleased » part of `CHANGELOG.md`, and updates `CLAUDE.md`'s status if it changes what the app does.

| # | Ticket | Kind | Size | Depends on | Migration | Paid eval |
| ---- | ---- | ---- | ---- | ---- | ---- | ---- |
| 1 | Keywords are never lost or left in the dates (done) | bug | S | | | |
| 2 | No scrollbar on an experience's title (done) | bug | XS | | | |
| 3 | The original offer's link, everywhere (done) | feature | S | | | |
| 4 | Delete an offer with its application (done) | feature | S | | | |
| 5 | Monthly salaries (done) | bug, feature | M | | 0031 | `extract_offer` |
| 6 | Places with a radius (done) | feature | M | | | |
| 7 | The CV's PDF preview can be switched off (done) | feature | S | | 0030 | |
| 8 | A library of letter blocks (done) | feature | M | | 0027 | |
| 9 | The letter workshop, by hand (done) | feature | L | 8 | 0028 | |
| 10 | Adapt the blocks to the offer (done) | feature | L | 9 | 0029 | `adapt_letter`, new |
| 11 | A GitHub release for each version (done, past releases to create) | feature | S | | | |
| 12 | Prepare the release (done, to try and merge) | release | S | all | | |

Suggested order: 1 and 2, then 3 and 4, then 8, 9 and 10 (the most valuable part), with 5, 6, 7 and 11 in parallel. Tickets 3, 4 and 5 edit the same offer screens, and 5 and 6 the same filters: take each group one after the other.

---

## 1. Keywords are never lost or left in the dates

**Reported:** a parsing bug with the hashtags on experiences.

**Cause, reproduced on 0.3.1.** Three rules decide what a keyword is, and they disagree: `SIMPLE_TAG` and `TAG_TOKEN` (`domain/profile.py`), `_TAG_WORD_RE` (`domain/cv_fields.py`), and the bubbles of `TagInput.svelte`, which accept anything. A keyword must start with a letter and hold only letters, digits, and a few signs.

| Typed at the end of `### Studio Plume — Productrice — 2020 – 2023` | What is stored |
| ---- | ---- |
| `#montage #3D` | end date `2023 #montage #3D`, no keyword: one bad keyword takes the good ones with it |
| `#fiction, #documentaire` | end date `2023 #fiction,`, keyword `documentaire` |
| `#R&D`, `#16mm`, `#long-métrage/série` | left in the end date, so printed on the CV |
| `#"3D"`, `#"R&D"` | the keyword disappears |

In the form, a bubble `3D`, `4K`, `16mm`, `R&D`, `C#`, `film/série` or `Avid®` is removed on save, with a warning that says a keyword starts with a letter.

**Expected**

- One rule, in one place, used by the text format, the form and the diagnostics: a keyword is any text without quotes, commas, angle brackets, a `#` at its start, or a line break. It is written bare when it is one simple word, quoted otherwise. `C#` is kept.
- In the text, keywords separated by commas are read as several keywords.
- A bare word that starts with a digit (`#3D`) is a keyword at the end of an experience's title. A lone number is not: `Saison #2` and `Livré #1 des audiences` stay text.
- No keyword is dropped silently: what cannot be read stays visible and gets a diagnostic on its line.
- A CV already stored with keywords in its dates is repaired by its next save.

**Checks:** the table above as one parametrized test, the round trip of `cv_fields.py` (form → text → form) on the same keywords.

**To confirm with the tester:** the exact keyword that failed, to be sure it is one of these.

## 2. No scrollbar on an experience's title

**Cause, measured in Chrome on 0.3.1.** `TextField.svelte` is a textarea. `@tailwindcss/forms` fixes its line height at 24 px, and the company's name is set in 22 px, extra bold. Since 0.3.1 loads Ysabeau for real, the letters need 26 px: the field overflows by 2 px and can scroll. On systems where scrollbars are always visible, one appears. With a fallback font, nothing overflows.

**Expected:** the line height follows the text's size in `TextField`, whatever the class given, and the field never scrolls. Check `RuledArea` too, whose lines must stay on its rules.

**Checks:** a Playwright assertion that no `TextField` of the CV form has `scrollHeight > clientHeight`, with a short name and one that wraps.

## 3. The original offer's link, everywhere

**Today:** an offer has a `url`, shown in small print on its page only. The offers table, the applications table and the application's page do not show it, and the application's data does not hold it. An address is found only when the pasted text contains it, which is rarely the case.

**Expected**

- A « Lien de l'annonce » field, optional, next to the paste field on « Offres ». It goes to the offer extracted from the text. When the text yields several offers, it is not applied, and the screen says so.
- A visible « Voir l'annonce » link, opened in a new tab, in each row of both tables and at the top of both pages. Nothing is shown when there is no address.
- `web_url` stays the only way in: `http` and `https` only.
- The address given by the user replaces the one the model read.

**Out of scope:** a link on a spontaneous application, which has no offer.

**Checks:** API tests for one offer, several offers, a known offer completed and a `javascript:` address; one Playwright case per screen.

## 4. Delete an offer with its application

**Today:** the button is disabled and the API answers 409 while an application follows the offer. The new rule is in `docs/decisions/2026-12-23-delete-an-offer-with-its-application.md`.

**Expected**

- The trash button is always active, in the table and on the offer's page.
- Without an application, the confirmation stays the short one of today.
- With an application, a dialog names the offer, then lists every application that goes with it: role, company, status, number of adapted CVs and letters, and any send still waiting for approval. The confirm button says what it does: « Supprimer l'offre et sa candidature ». The focus starts on « Annuler ».
- Everything happens in one transaction: the application is deleted as its own page does it (hidden, its history kept), its sends still waiting are rejected, and the offer is erased. What was already sent stays archived, and the dialog says so.
- The API still answers 409 unless the request says it includes the application, so an open tab that does not know about an application cannot delete it unseen.

A live offer has at most one live application (a unique index), so the list holds one today. The API returns a list all the same.

**Checks:** API tests for the 409, the cascade, a waiting send, a send already gone and another account's offer; one Playwright case that cancels, then confirms.

## 5. Monthly salaries

**Today**

- The extraction prompt asks for a yearly salary and tells the model to leave a monthly allowance out: the amount is lost.
- The correction form refuses it. Its fields have `step="1000"`, so the browser blocks the save for `1400`, and for `21600` too.
- `salaryLabel` rounds to thousands: 1 400 € would read « 1 k€ ».
- No code path was found where the extraction itself fails on a monthly salary. If a tester saw an error there, the number of the call on « Suivi de l'IA » is needed.

**Expected**

- An offer keeps the amounts as stated, with their period: per year or per month (`salary_period`, migration 0031, existing offers per year).
- The form asks for the period next to the amounts, and accepts any whole amount.
- The screens show the salary as stated: « 1 400 € / mois », « 55 k€ – 62 k€ ».
- Sorting, the minimum salary filter and `score_offer` read a yearly equivalent, twelve times the month, computed in code by one function. `score_offer`'s prompt does not change.
- A merge fills the amounts and their period together, never one without the other.
- `extract_offer` v4 returns the period. `ext-07` in its suite gains the expected amounts, and two cases are added: a monthly job, and an offer that states both.

**Adoption:** v4 becomes active only once the user has run the suite and it is at least as good as v3 (108/108 fields, 21/21 counts). The form and the display can land before.

**Out of scope:** daily and hourly rates. The period is an enumeration, so they can be added.

## 6. Places with a radius

**Today:** `apply_hard_filters` looks for the accepted place inside the offer's city: « Paris » does not match « Bagneux ».

**Expected**

- The user still types a town's name. « Paris » then means Paris and everything within the radius, its suburbs included, and « Toulouse » takes Blagnac and Colomiers: there is no list to fill in.
- One radius for all the places in « Objectifs »: exact place, 10, 30, 50 or 100 km, 30 by default, existing objectives included.
- Under the field, the screen says how each place was understood, with a few of the towns it covers, or that it was not recognized.
- An offer passes when one of its cities is within the radius of one accepted place, measured between town centres.
- Distances come from a table of French towns shipped with the app (name, department, latitude, longitude), built from the public data of geo.api.gouv.fr by a script in `scripts/`, with its licence noted. No network call at run time, and no model call: a filter is deterministic code.
- « Paris 11e », « Lyon Cedex 03 », « Bagneux (92) » and « 92220 Bagneux » are recognized.
- Several towns share a name: without a department, the offer passes if one of them is within the radius. A filter eliminates only on a known value that fails it.
- A place not in the table, abroad for instance, keeps today's text comparison.
- An eliminated offer says why with the distance: « lieu non retenu : Lyon, à 390 km de Paris ».

**Studied: a list of towns per place.** INSEE publishes the towns of each urban area, so « Paris » could stand for that list. It follows the real shape of a city, but the user cannot widen or narrow it, and it says nothing of a small town outside any area. The radius gives the same result for the cases reported, with one setting. To revisit if testers find it wrong around a given city.

Changing the objectives' shape makes the existing scores stale, so the first visit offers to score again, with calls that cost. Offers dismissed by the user stay dismissed.

**Checks:** one table of cases (suburb, homonyms, district, postal code, abroad, exact place) and the « Objectifs » form in Playwright.

## 7. The CV's PDF preview can be switched off

**Reported:** the model's choices and rewrites are useful even to someone who does not use the PDF, whose panel takes a third of the screen.

**Expected**

- An « Aperçu du PDF » switch in the « Options » card of the adaptation screen, kept for the account (migration 0030), on by default. It applies to every adapted CV.
- Off, the panel goes, the choices take the full width, and no PDF is produced while the user edits.
- The two downloads stay available. The PDF is then produced on demand, and the page limit is checked at that moment with today's messages.
- Each line gets a « Copier » button for its text, since the wording is what is used without the PDF.

The letter keeps its preview: the PDF is what is sent there.

**Checks:** Playwright: off, no request to `/pdf` while editing; a download still works; the choice survives a reload.

## 8. A library of letter blocks

**The need:** for some people, the letter is the main document. They reuse paragraphs they have written, rather than one reference letter. The decision is in `docs/decisions/2026-12-23-letters-are-built-from-blocks.md`.

**Expected**

- A « Blocs de lettre » screen, in the menu, replaces « Lettre de référence » on « Mon CV » (first a card there, moved after the user's trial). The user adds, names, edits, reorders and deletes blocks, each with a name of their own (« Accroche fiction », « Fin classique »). Names are unique in an account.
- `letter_blocks` replaces `letter_examples` (migration 0027). An existing reference letter becomes one block named « Lettre de référence »: nothing is lost.
- The model will read these texts: a block with an e-mail, a phone number or a link is refused at save, as the reference letter is today, and identity values are redacted before any call.
- `draft_letter` keeps its tone reference: it receives the blocks joined, within today's 8 000 characters. Its prompt does not change, so its eval stays valid.
- Unsaved input goes through `Unsaved`.

**Checks:** API tests (create, rename, reorder, delete, contact details refused, another account), the migration, and one Playwright case.

## 9. The letter workshop, by hand

**Today** a letter can only start from a model call, and holds exactly three slots.

**Expected**

- A letter is an ordered list of paragraphs. The template still owns the date, the recipient, the subject, the closing and the signature.
- « Composer une lettre » on the application's page opens an empty letter with no model call. It works with no Anthropic key.
- The workshop shows the block library beside the letter. A click adds a copy of the block, which can be edited, moved and removed. Everything also works from the keyboard.
- The user can write a free paragraph, and save any paragraph to the library as a new block.
- Editing a paragraph never changes the block it came from, and changing a block never changes a letter.
- « Rédiger une lettre » stays: its three passages arrive as three paragraphs, with their checks and refusals.
- Existing letters open as before, their three slots turned into paragraphs (migration 0028).
- The offer's text can be read without leaving the screen. The PDF preview is closed by default and opens on request; the one-page limit and the download stay. The word limits per slot apply only to what the model writes.

The user validated a clickable mock-up of the screen on 2026-12-23.

**Checks:** the letter tests adapted, the migration on a letter with a refused slot, a letter made with no client configured, one Playwright case from the library to the downloaded PDF.

## 10. Adapt the blocks to the offer

**Expected**

- « Adapter à l'offre » in the workshop, for the whole letter or one paragraph, in one call. It is always optional.
- A new `adapt_letter` task (Sonnet 5.5): it receives the letter's paragraphs with their ids, the offer, the company notes and the CV's elements, and returns a text for each id. It cannot add, drop or reorder paragraphs.
- Each proposal is shown beside the user's text, with the differences visible. Nothing is replaced before a click: accept, refuse, or edit, paragraph by paragraph.
- Code checks each proposal. Figures and names must come from the paragraph itself, the CV, the offer or the notes. A refused proposal leaves the user's text in place and says why.
- The length stays close to the original's, with a limit enforced by code.
- With no offer (a spontaneous application), it draws on the role, the company and the notes.

Here a block is a source, unlike the reference letter, whose facts were refused: these are the user's own words, chosen for this letter.

**Adoption:** a new suite of fictional cases, several non-technical profiles among them, with invented facts, an offer that carries instructions, and a paragraph that needs no change. The threshold is set with the user after the first run, which they make with their key.

## 11. A GitHub release for each version

**Today** a version is a bare tag whose message says « see CHANGELOG.md », and the repository has no GitHub release. The changelog mixes what changed for the user with how it was done.

**Expected**

- Pushing a `v*` tag creates a GitHub release named after the version, whose text is that version's part of `CHANGELOG.md`. A job of `release-image.yml` does it, after the image is published, and it alone gets `contents: write`.
- The changelog is clearer: a version opens with one or two sentences on what it brings, then short lines on what the user can now do or what no longer breaks. Technical detail goes under « Upgrading », or away.
- A test fails when the version in `pyproject.toml` has no changelog entry, and the script that extracts an entry is tested.
- The entries 0.2.0 to 0.3.1 are written again in this form, and their releases are created once from the existing tags, with the user's agreement.

There is no screen for it in the app.

## 12. Prepare the release

- The changelog, the version (0.4.0) in the three `pyproject.toml` files, `docs/features.md`, and the README's screenshots.
- `make check`, `make e2e` and `make smoke`, and the migrations tried on a database at 0.3.1.
- The whole path walked in a browser on a fictional account: a letter from blocks, by hand then adapted, and an offer deleted with its application.
- The final pull request to `main`. The user tries it locally, then merges it, which publishes the image and creates the release.
- « Upgrading » says to back up the database first: migrations 0027 to 0031, one of which replaces the reference letter.
