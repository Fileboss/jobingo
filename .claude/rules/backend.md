---
paths:
  - "apps/api/**"
  - "packages/**"
  - "tests/**"
  - "scripts/**"
---

# Backend rules

## Conventions

- Route handlers are plain `def`, because they run blocking database and rendering code in the threadpool. A test enforces it.
- Connections autocommit. Code that writes several statements opens `with conn.transaction():`, so a write is committed before the response leaves.
- A migration is a new numbered file, and an applied one is never edited. Numbers can collide between branches: the branch merged second renumbers its unmerged migration.
- Development data is kept. A migration carries existing rows forward, and no step may require resetting the main database or re-entering data. Never suggest `docker compose down -v`.
- Every business row has a `user_id`, and queries on business tables always filter on it. The one exception is the observability page for the accounts `OBSERVABILITY_USERS` names, which reads every account's calls and log (`docs/decisions/2026-12-03-observability-for-named-accounts.md`).
- All access to the current user goes through one FastAPI dependency (`get_current_user`), which reads the session cookie. `main.py` puts it on every router but health and the login, and a test asks every route without a session.
- Accounts and passwords come from the command line only (`jobingo.cli`, `make account-create`): no route creates an account or resets a password.
- After changing an API route or schema, run `make api-types` and commit the regenerated `apps/web/openapi.json` and `schema.d.ts`. They come from that command only, including when resolving a merge conflict.

## Dependencies flow one way

`api → hitl → services → llm | connectors | render → domain`

- `llm` never reaches identity, `services`, `connectors`, `hitl`, `render` or `api`.
- Only `hitl.executor` imports the SMTP connector.
- Code carrying model output cannot write the user's source CV. Only `services.cv_editor` can, and only the API's CV routes import it (`tests/test_architecture.py`).
- The identity's known values are replaced by `[CANDIDAT]` before each model call (`services.identity.redaction_values`): the name and its parts, the contact details, the profile handles, and the mailbox's own addresses when mail is read. This is best effort, not a guarantee.
- Services call the model only through `llm.journal.run_task`, passing `redaction_values` from `services.identity`. Only `llm.factory` builds the real client, and a test checks it.

## Model calls

- Every call is journalled in `llm_calls`, failed ones with what they cost, and whatever derives from a call stores its `llm_call_id`.
- Log what is worth monitoring with `jobingo.logs.event(log, "area.what", level, user_id=..., llm_call_id=..., **fields)`: it lands in `app_events` and on the observability page. Fields are ids, counts, categories and short reasons, never a prompt, a mail or a CV. Every model-derived decision and every human decision on one logs an event with its call id.
- Costs come from `llm/pricing.py`, USD per million tokens. A model without a price is refused, since it would make every cost and cap wrong.
- Untrusted text in a task input is `UntrustedText`, or goes through the `xml` filter: `<` and `>` are escaped. Templates render with `StrictUndefined`.
- A task is a module in `llm/tasks/`, listed in `llm.tasks.TASKS`, with versioned prompts in `llm/prompts/<task>.v<N>[.system].md`, and an eval suite in `evals/suites.py`. Changing a prompt means a new version, adopted only once its eval is at least as good. Prompt examples are fictional and never an eval case: a test checks it.
- Strict structured output forbids free-form mappings: a `dict` field travels as a list of pairs through `Task.schema_model`.

The layer contracts, the SMTP one included, are in `pyproject.toml`.

## Rendering

- Only `render/pdf.py` imports WeasyPrint: it fixes the library path on Apple Silicon. Its fetcher reads `data:` URIs and files under the template directory only.
- Identity and photo reach `render_cv` as parameters, never in the selection. The photo is embedded only when its option is on. Nothing from a render goes in a log, not even an exception's message.
- In the template's CSS: no `position: relative`, no hyphenation, no `text-transform`. The panel stays the first block of the document.
- The panel is absolutely positioned, so what runs past its page is cut with no extra page. `verify_cv_pdf` is what detects it, and `X-Missing-Items` tells the client. Render tests skip without Pango: read `pytest -rs`.
- The template embeds its font (Lato, `fonts/`), so the page count does not depend on the machine. `render_pdf` needs its `FontConfiguration` for that, and a test checks the PDF's fonts.

## Request security

The app is reached locally and, on the hosted release, through a reverse proxy over HTTPS. Any web page in the browser can still try to call it.

- Every route but health and the login needs a session: an `HttpOnly`, `SameSite=Lax` cookie, `Secure` by default, of which the database keeps only the token's SHA-256.
- Reject any `Host` but the local ones and `PUBLIC_URL`'s, against DNS rebinding.
- Mutating routes accept JSON only and check `Origin` against the same list.
- Locally, bind `127.0.0.1`. In the container the app listens on all interfaces, and the compose file publishes its port on `127.0.0.1` only, for the proxy. HSTS and TLS are the proxy's.
- Only the login reads the client's address, to throttle failures by name and address. In the image, uvicorn takes it from `X-Forwarded-For` sent by private addresses only (`FORWARDED_ALLOW_IPS`): the proxy must set or append the client's address, as Caddy does by default and nginx with `$proxy_add_x_forwarded_for`.
- A request holds one connection of the pool and never asks it for a second: a dozen at once would block the app. The event log has a pool of its own.
- `BodyLimitMiddleware` refuses a body over 15 MiB before it is read. Raise it with any larger upload.
- `SMTP_DRY_RUN=1` by default, and `MAIL_ENABLED=false` on the hosted release.
- API responses are `no-store`, and those carrying identity or a PDF are never logged. The container runs without uvicorn's access log, since a query string can carry what the user typed.
