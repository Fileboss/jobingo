"""CI starts the servers the tests reach, as docker-compose.yml sets them up locally, and a
version tag finds its release notes."""

import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml
from scripts.release_notes import release_notes

ROOT = Path(__file__).parent.parent


def _load(path: str) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))
    return loaded


def test_the_backend_job_runs_every_default_compose_service():
    """Mailpit was missing from CI: the approval queue's tests failed there only."""
    compose: dict[str, Any] = _load("docker-compose.yml")["services"]
    local = {name: s["image"] for name, s in compose.items() if "profiles" not in s}
    ci: dict[str, Any] = _load(".github/workflows/ci.yml")["jobs"]["backend"]["services"]
    assert {name: s["image"] for name, s in ci.items()} == local


def test_the_current_version_has_release_notes_and_is_the_same_everywhere():
    versions = {
        tomllib.loads((ROOT / path).read_text(encoding="utf-8"))["project"]["version"]
        for path in ("pyproject.toml", "packages/core/pyproject.toml", "apps/api/pyproject.toml")
    }
    [version] = versions
    assert release_notes((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), version)


def test_release_notes_are_one_versions_entry_with_its_lines_joined():
    changelog = (
        "# Changelog\n\n## 0.2.0 — 2026-12-03\n\nTwo\nlines.\n\n"
        "### New\n\n- One\n  item.\n- Two.\n\n## 0.1.0\n\nFirst.\n"
    )
    assert release_notes(changelog, "0.2.0") == "Two lines.\n\n### New\n\n- One item.\n- Two.\n"
    assert release_notes(changelog, "0.1.0") == "First.\n"
    with pytest.raises(ValueError, match="no entry for 0.2"):
        release_notes(changelog, "0.2")
