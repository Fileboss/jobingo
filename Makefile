# In a worktree, this file sets its ports and database (scripts/worktree.sh).
-include .jobingo-worktree

API_PORT ?= 8000
export

.PHONY: account-create account-password account-list db-up db-down mail-up ats-up ats-down ats api web api-types test lint typecheck check check-guardrails \
	e2e smoke screenshots eval agent agent-front agent-back pair worktree worktree-rm

db-up:
	docker compose up -d --wait postgres

# Local mail servers for development and tests: Mailpit (SMTP, http://127.0.0.1:8025)
# and GreenMail (IMAP, a fictional mailbox, empty at each start).
mail-up:
	docker compose up -d mailpit greenmail

# The ATS check's parsers, off by default (docs/ats-check.md): Tika on :9998 and
# Affinda's resume parser on :8090, with no route out of this machine.
ats-up:
	docker compose --profile ats up -d

ats-down:
	docker compose --profile ats stop tika affinda ats-gateway

# What a recruiting tool reads from a CV: `make ats ARGS=path/to/cv.pdf`, or a fictional
# CV without ARGS.
ats:
	uv run python scripts/ats_check.py $(ARGS)

# Every container, the ATS check's included. The volumes, and the data in them, stay.
db-down:
	docker compose --profile ats down

# Accounts exist only through these: there is no sign-up in the app. The password is
# asked twice, never passed as an argument.
account-create:
	uv run python -m jobingo.cli account create $(NAME)

account-password:
	uv run python -m jobingo.cli account password $(NAME)

account-list:
	uv run python -m jobingo.cli account list

api:
	uv run uvicorn --factory jobingo_api.main:create_app --host 127.0.0.1 --port $(API_PORT) --reload

web:
	pnpm dev

# Regenerate the API contract, then the client's types from it.
api-types:
	uv run python scripts/export_openapi.py
	pnpm --filter @jobingo/web run api-types

test:
	uv run pytest -q

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run lint-imports

typecheck:
	uv run pyright

check-guardrails:
	uv run python scripts/check_guardrails.py

# Everything, on both sides. The database must be up (make db-up).
check: lint typecheck test check-guardrails
	pnpm check
	pnpm lint
	pnpm test

e2e:
	pnpm --filter @jobingo/web exec playwright test

# The release image, started as deploy/compose.example.yml does and checked end to end:
# login, isolated accounts, mail off, a PDF, clean logs. Its own project and volume.
smoke:
	uv run python scripts/smoke_image.py

# The README's screenshots in docs/images, on fictional data, with no database or model.
# Needs Google Chrome, whose PDF viewer shows the CV and the letter.
screenshots:
	uv run python scripts/screenshot_data.py
	pnpm --filter @jobingo/web exec playwright test -c playwright.screenshots.config.ts

# Paid: runs the eval suites against the API with the eval-only key in evals/.env,
# capped at 1 $ unless ARGS says otherwise. ARGS=--task select_cv_content, --max-usd 2,
# --compare select_cv_content. The database must be up. See evals/run.py.
eval:
	uv run python -m evals.run $(ARGS)

# Claude Code sessions, see docs/parallel-work.md. ARGS goes to claude: ARGS=--continue
agent:
	@sh scripts/agent.sh full $(ARGS)

agent-front:
	@sh scripts/agent.sh front $(ARGS)

agent-back:
	@sh scripts/agent.sh back $(ARGS)

# Both agents in the background, in this checkout. /pair writes the brief.
pair:
	@sh scripts/pair.sh "$(BRIEF)"

worktree:
	@sh scripts/worktree.sh new $(NAME)

worktree-rm:
	@sh scripts/worktree.sh rm $(NAME)
