"""Start the image as `deploy/compose.example.yml` does, and check it end to end.

Usage: `make smoke` (needs Docker). Its own compose project, `jobingo-smoke`, on its own
port, with the committed fictional example settings: it never touches the development
database, and its throwaway volume is removed at the end. Checks the login, two isolated
accounts, mail off, a real PDF rendered in the image, and logs free of the identity.
"""

import base64
import io
import json
import os
import subprocess  # nosec B404
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, cast

from pypdf import PdfReader

ROOT = Path(__file__).parent.parent
PROJECT = "jobingo-smoke"
PORT = 18000
BASE = f"http://127.0.0.1:{PORT}"
PASSWORD = "a fictional smoke password"
IDENTITY = {"name": "Alex Moreau", "email": "alex.moreau@jobingo.test"}
CV = (ROOT / "tests" / "fixtures" / "cv.fr.md").read_text(encoding="utf-8")
ENV = {
    **os.environ,
    "APP_PORT": str(PORT),
    "POSTGRES_PASSWORD": "a-fictional-smoke-database-password",
    # Relative to the compose file: the committed, fictional example.
    "ENV_FILE": ".env.example",
}

type Answer = tuple[int, dict[str, str], bytes]


def compose(*args: str, stdin: str | None = None) -> str:
    command = ["docker", "compose", "-p", PROJECT, "-f", "deploy/compose.example.yml", *args]
    done = subprocess.run(  # nosec B603
        command, cwd=ROOT, env=ENV, input=stdin, capture_output=True, text=True, check=False
    )
    if done.returncode != 0:
        raise SystemExit(f"{' '.join(args)} failed:\n{done.stdout}\n{done.stderr}")
    return done.stdout + done.stderr


def request(method: str, path: str, body: Any = None, cookie: str = "") -> Answer:
    data = None if body is None else json.dumps(body).encode()
    headers = {"Content-Type": "application/json"} if body is not None else {}
    if cookie:
        # By hand: a cookie jar never sends a Secure cookie over plain HTTP.
        headers["Cookie"] = cookie
    sent = urllib.request.Request(f"{BASE}{path}", data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(sent, timeout=30) as response:  # nosec B310
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read()


def log_in(username: str) -> str:
    credentials = {"username": username, "password": PASSWORD}
    status, headers, _ = request("POST", "/api/session", credentials)
    assert status == 200, status
    cookie = headers["set-cookie"]
    assert "HttpOnly" in cookie and "Secure" in cookie, cookie
    return cookie.split(";")[0]


def check(cookie: str, other: str) -> None:
    assert request("GET", "/api/health")[0] == 200
    assert request("GET", "/api/me")[0] == 401
    assert request("POST", "/api/session", {"username": "alex", "password": "wrong"})[0] == 401
    status, headers, page = request("GET", "/")
    assert status == 200 and b"<html" in page.lower(), "the client is served"
    assert headers["x-frame-options"] == "DENY"

    me = json.loads(request("GET", "/api/me", cookie=cookie)[2])
    assert me["username"] == "alex" and me["mail_enabled"] is False, me
    assert request("POST", "/api/mail/sync", cookie=cookie)[0] == 403

    assert request("PUT", "/api/identity", IDENTITY, cookie=cookie)[0] == 200
    current = json.loads(request("GET", "/api/cv/fr", cookie=cookie)[2])
    draft = {"draft": {"mode": "text", "text": CV}, "expected_sha256": current["sha256"]}
    saved = request("PUT", "/api/cv/fr", draft, cookie=cookie)
    assert saved[0] == 200, saved[2][:300]
    status, _, pdf = request("GET", "/api/cv/fr/pdf", cookie=cookie)
    assert status == 200 and pdf.startswith(b"%PDF"), (status, pdf[:200])
    # The embedded font, so the page count is the same as on the developer's machine.
    fonts: set[str] = set()
    for page in PdfReader(io.BytesIO(pdf)).pages:
        resources = cast(dict[str, Any], page["/Resources"])
        for font in cast(dict[str, Any], resources["/Font"]).values():
            fonts.add(str(font["/BaseFont"]))
    assert fonts and all("Lato" in font for font in fonts), fonts

    # An offer dropped as a file: the CV's PDF reads as text, and antiword is in the image,
    # since a .doc it cannot read is refused for its content, not for a missing program.
    read = request(
        "POST", "/api/offers/file", {"data_base64": base64.b64encode(pdf).decode()}, cookie=cookie
    )
    assert read[0] == 200 and json.loads(read[2])["text"], read[2][:300]
    not_word = base64.b64encode(bytes.fromhex("d0cf11e0a1b11ae1") + bytes(504)).decode()
    refused = request("POST", "/api/offers/file", {"data_base64": not_word}, cookie=cookie)
    assert refused[0] == 400 and "bien un document Word" in json.loads(refused[2])["message"], (
        refused[2]
    )

    assert json.loads(request("GET", "/api/identity", cookie=other)[2])["name"] == ""
    assert request("GET", "/api/applications", cookie=other)[2] == b"[]"


def main() -> int:
    try:
        compose("up", "-d", "--build", "--wait")
        for username in ("alex", "sam"):
            create = ("exec", "-T", "app", "python", "-m", "jobingo.cli", "account", "create")
            compose(*create, username, stdin=f"{PASSWORD}\n")
        check(log_in("alex"), log_in("sam"))
        time.sleep(1)
        logs = compose("logs", "app")
        leaked = [value for value in IDENTITY.values() if value in logs]
        assert leaked == [], f"the server's logs hold {leaked}"
        print("smoke test passed: login, isolation, mail off, PDF, clean logs")
        return 0
    finally:
        # This project's own throwaway volume, never the development one.
        assert PROJECT != "jobingo"
        compose("down", "--volumes", "--remove-orphans")


if __name__ == "__main__":
    sys.exit(main())
