import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import pytest

CONFIG_PATH = Path(__file__).parents[2] / "config" / "environments.toml"
LOCAL_ENV_PATH = CONFIG_PATH.with_name("local.env")
KEYS = ("api_origin", "login_origin", "client_id", "redirect_uri", "scope")

AUTHORIZE_PATH = "/2.0.0/oauth2/authorize"
TOKEN_PATH = "/2.0.0/oauth2/token"
TIMEOUT = (10, 5)
BROWSER_TIMEOUT = 5


@dataclass(frozen=True)
class Environment:
    code: str
    api_origin: str
    login_origin: str
    client_id: str
    redirect_uri: str
    scope: str
    ca_bundle: str | None

    @property
    def authorize_url(self) -> str:
        return f"{self.login_origin}{AUTHORIZE_PATH}"

    @property
    def token_url(self) -> str:
        return f"{self.api_origin}{TOKEN_PATH}"


def load_environment(code: str) -> Environment:
    with CONFIG_PATH.open("rb") as file:
        table: object = tomllib.load(file).get(code)

    values = cast(dict[str, object], table) if isinstance(table, dict) else {}
    if set(values) != set(KEYS) or not all(isinstance(value, str) and value for value in values.values()):
        raise ValueError(f"[{code}] in {CONFIG_PATH} needs non-empty strings for exactly: {', '.join(KEYS)}")

    # Overrides apply here once, so every URL in a run points at the same servers.
    return Environment(
        code=code,
        api_origin=(os.getenv("MEDMIJ_BASE_URL") or str(values["api_origin"])).rstrip("/"),
        login_origin=(os.getenv("LOGIN_BASE_URL") or str(values["login_origin"])).rstrip("/"),
        client_id=str(values["client_id"]),
        redirect_uri=str(values["redirect_uri"]),
        scope=str(values["scope"]),
        ca_bundle=os.getenv("CA_BUNDLE") or None,
    )


def load_local_env() -> None:
    """Read KEY=VALUE lines from config/local.env. Variables already set, as in CI, win."""
    if not LOCAL_ENV_PATH.exists():
        return

    for line in LOCAL_ENV_PATH.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator and not key.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip())


def required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        pytest.skip(f"{name} is not configured")

    return value
