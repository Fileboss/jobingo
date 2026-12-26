"""The account the `client` fixture logs in as, and how to log in as another one."""

from fastapi.testclient import TestClient

from jobingo.db import Conn
from jobingo.domain.users import User
from jobingo.services.accounts import create_account

TEST_USERNAME = "test-account"
TEST_PASSWORD = "a fictional password"


def log_in_as(client: TestClient, conn: Conn, username: str) -> User:
    """Creates the account and logs the client in: its cookie jar now holds the session."""
    user = create_account(conn, username, TEST_PASSWORD)
    response = client.post("/api/session", json={"username": username, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text
    return user
