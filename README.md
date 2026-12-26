# Jobingo

An AI job search assistant that keeps the AI on a short leash. It collects and ranks job offers, tracks applications, tailors a CV and a cover letter to each offer, and drafts replies to recruiters. Nothing leaves without a human click.

**Status: work in progress.** Every part of the job search works end to end. A fictional demo seed and a guided tour come next. The interface is in French.

![The diff screen of a CV adapted to an offer: what the model kept, rewrote or left out, next to the real PDF](docs/images/adapted-cv.png)

## What it does

- **One CV, adapted per offer.** You keep your whole career in one document, as index cards or plain text. For each offer, the model ranks what serves it and lightly rewrites a line; code checks every rewrite and fits the result to one page, and you settle it on a diff screen next to the real PDF.
- **Offers scored by your own criteria.** Paste an offer or drop a file: the model extracts it, your hard filters run in code, and code computes two scores, fit and salary, never mixed.
- **Applications and cover letters.** A status derived from a timeline of events, and letters whose passages may only use facts from declared sources.
- **Mail and one approval queue.** Incoming mail is classified and tied to applications; replies are drafted, and whatever leaves is frozen, approved by a click and sent by one executor.
- **Measured AI.** An observability page shows usage, cost, every call, the evals and the logs. Every figure is measured.

| Offers | Cover letter |
| ---- | ---- |
| ![The offers table, by fit then salary](docs/images/offers.png) | ![A cover letter next to its PDF](docs/images/letter.png) |

## Why it can be trusted

- **Personal data stays away from the model.** Identity is stored apart and put back by code at render and send time; the code that calls the model cannot import it, and known values are redacted before each call. This reduces exposure and is not an absolute guarantee: a CV or a mail can still identify someone.
- **The model has no tools.** It runs bounded tasks with typed inputs and validated outputs. Filters, scores, rendering and sending are deterministic code.
- **Each prompt has an eval**, and a change is adopted only if its result is at least as good.

The screenshots show the fictional persona Alex Moreau. **[Jobingo in detail](docs/features.md)** covers each screen, the eval results, the engineering foundations and how the repository is built with Claude Code under guardrails.

## Stack

SvelteKit and Svelte 5, TypeScript, Tailwind 4 · FastAPI, Pydantic v2, Python 3.12+, WeasyPrint · PostgreSQL, explicit SQL · Anthropic SDK behind an `LLMClient` interface · IMAP and SMTP, with Mailpit and GreenMail locally.

## Run it locally

You need Docker, [uv](https://docs.astral.sh/uv/), Node with `corepack enable`, and Pango for PDF rendering (`brew install pango` on macOS).

```sh
uv sync && pnpm install
make db-up mail-up              # Postgres and the local mail servers
make api                        # API at http://127.0.0.1:8000
make web                        # client at http://localhost:5173
make account-create NAME=alex   # an account to log in with
```

`make check` runs every check. To host it, see [`deploy/compose.example.yml`](deploy/compose.example.yml) and [the release plan](docs/release.md).
