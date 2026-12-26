# Changelog

What each version of the hosted release brings. Merging a new version into `main` publishes the
image as `ghcr.io/<owner>/jobingo:<version>`, then tags it and creates a GitHub release with the
text below (`docs/release.md`).

## 0.4.0 — 2026-12-23

Letters can now be built from your own paragraphs, with or without AI, and the offer filters
understand suburbs. From the testers' remarks.

### New

- **Letter workshop.** Keep the paragraphs you reuse on the new « Blocs de lettre » screen, then
  assemble them into a letter from an offer or an application, edit them, then copy the
  text into an e-mail or download the PDF. No AI is needed.
- **Adapt a letter to an offer.** The AI proposes a text for each paragraph, with its changes
  marked. Nothing changes until you accept.
- **Places include their surroundings.** « Paris » keeps an offer in Bagneux, « Toulouse » one
  in Blagnac. The distance is yours to set, 30 km by default, and regions work too.
- **Monthly salaries**, kept as the offer states them and compared over a year.
- **Link to the original posting**, in the tables and on each page, with a field to give it.
- **Delete an offer and its application together**, after a confirmation that lists what goes.
- **Hide the PDF beside an adapted CV**, and copy any line with one click.

### Fixed

- Keywords such as `3D`, `R&D` or `C#` are no longer lost, or printed in an experience's dates.
  A CV already affected is repaired the next time it is saved.
- The company's name in the CV form no longer shows a scrollbar.
- A burst of failed logins no longer blocks the app for everyone, and a request too large is
  refused before it is read.
- Failed logins are erased after about an hour, and old prompts after 90 days, without waiting
  for a restart. Logging in again closes the browser's former session.
- A new password that is easy to guess is refused. Existing passwords keep working.

### Changed

- CVs, letters and replies are written with Claude Sonnet 5.6.

### Upgrading

- **Back up the database first.** Migrations 0027 to 0031 run at startup and cannot be undone:
  the reference letter becomes a block, and each letter a list of paragraphs.
- **Check the server's model settings.** With `LLM_WRITING_THINKING=off`, Sonnet 5.6 is refused
  and the app does not start. Set `LLM_WRITING_THINKING=adaptive`, `LLM_WRITING_EFFORT=low` and
  `LLM_MODEL_WRITING=claude-sonnet-5-6`, or remove the three lines: these are the defaults.
  With `LLM_MODEL_WRITING=claude-sonnet-5-5` left in place, the app starts but keeps that model.
- Every offer shows once as « à noter », because of the new place filter.

## 0.3.1 — 2026-12-09

A more comfortable interface, mostly for the keyboard and for screen readers.

### Fixed

- The field in use is always visible when moving with the keyboard.
- The app shows its own fonts on every computer, instead of the system's.
- A form with a mistake says what is wrong under the field, and takes you there.
- An « Aller au contenu » link skips the navigation on every screen.
- The app stays light on a computer set to dark mode, and password managers no longer offer
  logins in its fields.

### Upgrading

- Nothing to do: no migration, no new setting.

## 0.3.0 — 2026-12-03

The AI monitoring page can be kept for the people who run the server.

### New

- **« Suivi de l'IA » for named accounts.** Those accounts see everyone's usage and costs,
  account by account. The others no longer see the page.

### Fixed

- On « Objectifs », the fields of a criterion no longer overlap.
- On an empty « Mon CV », the tabs no longer overlap.

### Upgrading

- Set `OBSERVABILITY_USERS` to the administrator's account. Left out, each account sees its own
  calls, as before.
- No migration.

## 0.2.0 — 2026-12-03

Offers that are easier to bring in and to correct, and scoring for every trade. From the first
testers' remarks.

### New

- **Drop an offer as a file**: Word, PDF, OpenDocument or text. You read the text before the AI
  does.
- **Correct or delete an offer.** An offer an application follows cannot be deleted.
- **Reference letter.** New letters take the tone of one you wrote, never its facts.
- **Your own scoring criteria**, one to six, with ready-made sets for several trades.
- **Nothing typed is lost** when you change screens before saving.
- **Keywords of several words**, such as « gestion de projet ».

### Changed

- The minimum salary accepts 0 €, for internships.

### Fixed

- Long texts no longer run out of their cards in the CV form.

### Upgrading

- **Back up the database first.** Migrations 0024 to 0026 run at startup, and 0026 cannot be
  undone: it turns the three fixed weights into criteria.
- The image now includes antiword, to read old Word files.

## 0.1.0 — 2026-11-22

The first private release: accounts created from the command line and a password login, with
each account's data kept apart. Mail can be switched off, and the AI's cost is capped for all
accounts together.
