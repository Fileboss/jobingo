from pydantic import BaseModel, ConfigDict


class User(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    username: str


class Preferences(BaseModel):
    """How the account wants its screens."""

    # The PDF beside an adapted CV while it is edited. Off, it is produced for a download only.
    cv_preview: bool
