import re
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql://jobingo:jobingo@127.0.0.1:5433/jobingo"
    # The session cookie is sent over HTTPS only. Browsers treat http://localhost as
    # secure, so local development keeps it on too.
    session_cookie_secure: bool = True

    allowed_hosts: list[str] = ["127.0.0.1", "localhost"]
    # The address the app is reached at behind a reverse proxy, such as
    # https://jobingo.example.org: its host is accepted, and writes from it too.
    # Empty, only the local hosts above are.
    public_url: str = ""
    # Each worktree has its own (scripts/worktree.sh). WEB_PORT is the Vite dev server's.
    api_port: int = 8000
    web_port: int = 5173
    web_build_dir: Path = Path("apps/web/build")
    # Committed eval results, read by the observability page. Runs are `make eval`.
    evals_results_dir: Path = Path("evals/results")

    # Off on the hosted release: no mailbox is read, nothing is sent, and the mail and
    # send routes refuse (docs/decisions/2026-11-22-no-mail-in-the-hosted-release.md).
    mail_enabled: bool = True

    # The accounts that see « Suivi de l'IA », by name, comma separated. Unset, every
    # account does, as in development; set, only those named, and empty, none.
    observability_users: Annotated[list[str] | None, NoDecode] = None

    # The mailbox the app reads and sends from. The defaults are the local servers of
    # docker-compose.yml (`make mail-up`); the Gmail values in .env replace them. The
    # passwords are server-side only, never shown or sent to the client.
    mail_imap_host: str = "127.0.0.1"
    mail_imap_port: int = 3143
    mail_imap_ssl: bool = False
    mail_imap_user: str = "alex@jobingo.test"
    mail_imap_password: SecretStr = SecretStr("jobingo")
    mail_inbox_folder: str = "INBOX"
    # Where job alerts land, when a filter moves them out of the inbox.
    mail_alert_folder: str = "INBOX"
    mail_smtp_host: str = "127.0.0.1"
    mail_smtp_port: int = 1025
    mail_smtp_ssl: bool = False
    mail_smtp_user: str = ""
    mail_smtp_password: SecretStr | None = None
    mail_from: str = "alex@jobingo.test"
    # Nothing is sent unless this is turned off, whatever the server.
    smtp_dry_run: bool = True

    # Without a key the app runs, and the AI features say they are not configured.
    anthropic_api_key: SecretStr | None = None
    # Starting hypotheses, adopted only once an eval measures them (docs/porting.md).
    # Thinking "off" sends `disabled`, or `between_tools` on Sonnet 5.5: both accept
    # effort low, medium or high only. Sonnet 5.6 always thinks: "adaptive" is its only
    # setting. Effort medium is what the evals measured.
    llm_model_fast: str = "claude-haiku-5-5"
    llm_fast_thinking: Literal["off", "adaptive"] = "off"
    llm_fast_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    llm_model_writing: str = "claude-sonnet-5-6"
    llm_writing_thinking: Literal["off", "adaptive"] = "adaptive"
    llm_writing_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    # Caps on what the model may cost, failed calls included. USD, like the prices.
    llm_daily_budget_usd: Decimal = Decimal(2)
    llm_monthly_budget_usd: Decimal = Decimal(30)

    @field_validator("public_url")
    @classmethod
    def _an_https_origin(cls, value: str) -> str:
        value = value.rstrip("/")
        if value and not re.fullmatch(r"https://[a-z0-9.-]+(:\d+)?", value):
            raise ValueError(
                "PUBLIC_URL is an https:// origin, such as https://jobingo.example.org"
            )
        return value

    @field_validator("observability_users", mode="before")
    @classmethod
    def _comma_separated(cls, value: object) -> object:
        if isinstance(value, str):
            return [name.strip().lower() for name in value.split(",") if name.strip()]
        return value

    def sees_observability(self, username: str) -> bool:
        return self.observability_users is None or username in self.observability_users

    @property
    def trusted_hosts(self) -> list[str]:
        # The host alone: the middleware compares the `Host` header without its port.
        hostname = urlsplit(self.public_url).hostname if self.public_url else None
        public = [hostname] if hostname else []
        return [*self.allowed_hosts, *public]

    @property
    def allowed_origins(self) -> list[str]:
        local = [
            f"http://{host}:{port}"
            for host in self.allowed_hosts
            for port in (self.api_port, self.web_port)
        ]
        return [*local, self.public_url] if self.public_url else local
