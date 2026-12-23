# The private release

The app goes on a server of the user's, for the user and two invited people who are not developers, for a real job search. The choices behind this plan are in `docs/decisions/`, dated 2026-11-22.

Each step is a small vertical slice, reviewable and working end to end, in this order. Tick a step when it lands.

## In scope

- Several accounts, each with its own data, behind a password login.
- Accounts created and passwords reset from the command line only.
- One Anthropic key on the server, with caps that cover all accounts together.
- Mail switched off: no mailbox read, nothing sent, no Échanges screen.
- An image, an example Docker Compose file and an example environment file.
- Error messages a non-developer understands. Computer only.

## Out of scope

Sign-up, password reset by mail, mail per account, phone layouts, a first-run tour, a feedback button, CV import. The server, the domain, the reverse proxy, TLS and the backups are in the user's infrastructure repository.

## Steps

### 1. Accounts and login

- [x] A password hash on each account (argon2), and a command to create an account and to set its password, which never takes the password as an argument, so it stays out of the shell history.
- [x] Sessions stored in the database, in a cookie that is `HttpOnly`, `Secure` outside local development and `SameSite=Lax`, with an expiry and a logout.
- [x] `get_current_user` reads the session. Without one, the API answers 401 and the client goes to a login screen in the "Classeur" direction.
- [x] Failed logins are slowed down and logged in `app_events`, with no password and no username that does not exist. Failures count by name and address (5), by address (20) and by name (50), so that someone guessing a name from elsewhere rarely locks its owner out. The proxy must set or append the client's address in `X-Forwarded-For`.
- [x] The existing account and its data are kept: the user sets its password with the command.
- [x] Local development logs in too: one code path everywhere. A throwaway database from `scripts/dev_db.py` (worktrees, `make pair`) gets the fictional account `alex`, password `alex-moreau-demo`.

### 2. Isolation between accounts

- [x] Every route, every query and every file served (PDF, HTML, `documents`) is read for its `user_id` filter.
- [x] Tests where account A asks for each kind of resource of account B, by id, and gets a 404.
- [x] The cost caps sum the spending of all accounts (`llm/journal.py` counts per account today).
- [x] "Suivi de l'IA": each account sees its own calls and events, with no view across accounts. The cap meters show every account's spending, since the caps are shared.

### 3. Mail off

- [x] One setting switches mail off. Then no mailbox is opened, the mail and send routes refuse, the Échanges screen leaves the navigation, and nothing offers to send.
- [x] CVs and letters stay downloadable, as PDF and HTML.
- [x] Tests for both settings.
- [x] `OBSERVABILITY_USERS` reserves « Suivi de l'IA » to named accounts, which see every account's usage, calls and log: the link and the screen go for the others, and its routes refuse them.

### 4. Ready to face the Internet

- [x] The allowed `Host` and `Origin` add `PUBLIC_URL`, an `https://` origin. Only the login reads the client's address, from `X-Forwarded-For` sent by private addresses (see step 1).
- [x] The security rules in `.claude/rules/backend.md` are rewritten for a login: what stays (JSON only, `Origin`, `no-store`, no identity in logs) and what changes (binding).
- [x] Response headers: CSP as today, `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `Cross-Origin-Opener-Policy` and `Permissions-Policy`. HSTS is left to the proxy.
- [x] No personal data in the server's logs: `make smoke` saves a fictional identity and checks the container's logs for it. The container runs without uvicorn's access log.

### 5. Image and examples

- [x] A multi-stage `Dockerfile`: client built with pnpm, server with uv, WeasyPrint and Pango installed, the embedded font checked by the render tests inside the image.
- [x] Migrations run at startup, as today, and `/api/health` serves the container's health check.
- [x] `deploy/compose.example.yml`: the app and Postgres, with no database port published and the app listening for the reverse proxy only. No GreenMail, Mailpit, Tika or Affinda.
- [x] `deploy/.env.example`, every value commented, with no real domain or secret.
- [x] CI builds the image and runs a smoke test against it.
- [x] Versions: a merge into `main` that raises the version in the `pyproject.toml` files publishes the image under it (`0.4.0`); any other merge publishes nothing, and `CHANGELOG.md` says what each version holds.
- [x] Releases: the same run then creates the `v*` tag and a GitHub release from the version's part of `CHANGELOG.md` (`scripts/release_notes.py`). An entry opens with a sentence or two on what the version brings, then short lines a user understands; what the person who runs the server must do goes under « Upgrading ».

### 6. Usable by a non-developer

- [x] Every error a user can meet reads clearly in French and says what to do: model unavailable or failed, cap reached, offer unreadable, CV too long for the page, session expired, server unreachable.
- [x] The whole path walked in a browser on a fresh fictional account, with mail off and the tests' fake model (no paid call): login, the CV with the form then the text, an offer pasted, an application, an adapted CV downloaded as PDF and HTML, a letter downloaded, logout. Found and fixed: the application page still showed an empty « Échanges » card with mail off.

### 7. Before inviting anyone

- [ ] Backups of the server's database are in place (infrastructure repository).
- [ ] The user creates the accounts and onboards each person on a call, including the known limit: the CV's content and the pasted offers go to the model, the identity does not. The accounts `OBSERVABILITY_USERS` names can read those prompts.
- [ ] The first weeks are followed on "Suivi de l'IA" and in `app_events`.
