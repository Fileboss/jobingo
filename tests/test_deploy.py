"""The deployment files say what the release promises. `make smoke` runs them for real."""

import re
from pathlib import Path
from typing import Any

import yaml

from jobingo.config import Settings

ROOT = Path(__file__).parent.parent
COMPOSE: dict[str, Any] = yaml.safe_load(
    (ROOT / "deploy" / "compose.example.yml").read_text(encoding="utf-8")
)
# Read by docker compose, not by the app.
COMPOSE_ONLY = {"POSTGRES_PASSWORD", "APP_PORT"}


def _example() -> dict[str, str]:
    lines = (ROOT / "deploy" / ".env.example").read_text(encoding="utf-8").splitlines()
    pairs = [re.match(r"^([A-Z][A-Z0-9_]+)=(.*)$", line) for line in lines]
    return {m.group(1): m.group(2) for m in pairs if m}


def test_the_app_is_published_for_the_local_proxy_only():
    services = COMPOSE["services"]
    assert all(port.startswith("127.0.0.1:") for port in services["app"]["ports"])
    assert "ports" not in services["postgres"]


def test_the_release_never_shares_the_development_project():
    """The development compose project is `jobingo`: its volume holds the real data."""
    assert COMPOSE["name"] != "jobingo"


def test_every_example_setting_exists():
    known = {name.upper() for name in Settings.model_fields} | COMPOSE_ONLY
    assert set(_example()) - known == set()


def test_the_example_turns_mail_off_and_secures_the_cookie():
    example = _example()
    assert example["MAIL_ENABLED"] == "false"
    assert example["SESSION_COOKIE_SECURE"] == "true"
    assert example["PUBLIC_URL"].startswith("https://")


def test_the_example_holds_placeholders_only():
    example = _example()
    assert "change" in example["POSTGRES_PASSWORD"]
    assert "change" in example["ANTHROPIC_API_KEY"]
    assert example["PUBLIC_URL"].endswith(".example.org")


def test_the_suggested_database_password_fits_in_a_url():
    """A base64 password often holds a `/`, which ends the credentials in DATABASE_URL."""
    text = (ROOT / "deploy" / ".env.example").read_text(encoding="utf-8")
    assert "openssl rand -hex" in text and "base64" not in text


def test_the_image_trusts_forwarded_addresses_from_private_networks_only():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    [allowed] = re.findall(r'FORWARDED_ALLOW_IPS="([^"]+)"', dockerfile)
    assert "*" not in allowed and "172.16.0.0/12" in allowed


def test_the_image_runs_as_a_user_without_the_access_log():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "\nUSER jobingo\n" in dockerfile
    assert '"--no-access-log"' in dockerfile
    assert "MAIL_ENABLED=false" in dockerfile


def test_the_image_never_gets_local_data_or_secrets():
    ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert {"**/.env", "**/.env.*", "data/", "evals/.env", ".git/"} <= set(ignored)
