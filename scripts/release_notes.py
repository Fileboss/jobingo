"""Prints a version's part of CHANGELOG.md, as the text of its GitHub release.

    python scripts/release_notes.py 0.4.0

The release workflow runs it for each new version. It uses the standard library only."""

import re
import sys
from pathlib import Path

CHANGELOG = Path(__file__).parent.parent / "CHANGELOG.md"


def release_notes(changelog: str, version: str) -> str:
    """Raises `ValueError` when the version has no entry, or an empty one."""
    heading = rf"^## {re.escape(version)}(?: — [^\n]*)?$"
    found = re.search(rf"{heading}\n(.*?)(?=^## |\Z)", changelog, re.MULTILINE | re.DOTALL)
    if found is None or not found.group(1).strip():
        raise ValueError(f"CHANGELOG.md has no entry for {version}")
    # A release shows every line break, and the changelog wraps its lines: join them back.
    return re.sub(r"(?<=\S)\n[ ]*(?=[^\s#-])", " ", found.group(1).strip()) + "\n"


if __name__ == "__main__":
    try:
        print(release_notes(CHANGELOG.read_text(encoding="utf-8"), sys.argv[1]), end="")
    except (IndexError, ValueError) as error:
        sys.exit(f"release notes: {error}")
