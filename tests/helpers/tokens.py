from __future__ import annotations

import base64
import json
import math
import re
from typing import cast
from uuid import uuid4

import requests

from helpers.config import TIMEOUT, Environment

# autorisatie.206: identifier, expiry, issuer, scope, token format and signature; nothing else.
ALLOWED_JWT_CLAIMS = {"jti", "exp", "iss", "scope"}
ALLOWED_JWT_HEADER = {"alg", "typ", "kid"}
TOKEN_FIELDS = {"access_token", "refresh_token"}

_ALPHABETS = ["0123456789", "abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "-_", "+/", "."]
_NINE_DIGITS = re.compile(r"(?<!\d)\d{9}(?!\d)")


class TokenClient:
    """Token requests over mTLS with the registered client binding."""

    def __init__(self, session: requests.Session, environment: Environment) -> None:
        self.session = session
        self.environment = environment

    def request(self, correlation_id: str, **form: str | None) -> requests.Response:
        """POST a token request; a None value omits that field."""
        headers = {"X-Correlation-ID": correlation_id, "MedMij-Request-ID": str(uuid4())}
        data = {name: value for name, value in form.items() if value is not None}

        return self.session.post(
            self.environment.token_url, data=data, headers=headers, allow_redirects=False, timeout=TIMEOUT
        )

    def redeem(self, code: str, correlation_id: str, **changes: str | None) -> requests.Response:
        """Exchange a code with the registered client binding, except for the changes."""
        form: dict[str, str | None] = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.environment.redirect_uri,
            "client_id": self.environment.client_id,
        }

        return self.request(correlation_id, **{**form, **changes})

    def refresh(self, refresh_token: str, correlation_id: str, **changes: str | None) -> requests.Response:
        form: dict[str, str | None] = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": self.environment.client_id,
        }

        return self.request(correlation_id, **{**form, **changes})


def is_rejected(response: requests.Response) -> bool:
    """A refused token request: a 4xx status and no credentials in the body."""
    return 400 <= response.status_code < 500 and not TOKEN_FIELDS & set(_json_or_empty(response))


def error_code(response: requests.Response) -> object:
    return _json_or_empty(response).get("error")


def entropy_bits(value: str) -> float:
    """Upper bound on guessing entropy: length times log2 of the alphabets the value uses."""
    size = sum(len(alphabet) for alphabet in _ALPHABETS if set(value) & set(alphabet))

    return len(value) * math.log2(size) if size else 0.0


def jwt_parts(token: str) -> tuple[dict[str, object], dict[str, object]] | None:
    """Return the header and claims of a JWS compact token, or None for an opaque token."""
    parts = token.split(".")
    if len(parts) != 3:
        return None

    try:
        return _decode(parts[0]), _decode(parts[1])
    except ValueError:
        return None


def has_bsn_like_value(claims: dict[str, object]) -> bool:
    """True when a claim value holds a nine-digit number that passes the BSN eleven-test."""
    text = json.dumps({name: value for name, value in claims.items() if name != "jti"})

    return any(_passes_eleven_test(match) for match in _NINE_DIGITS.findall(text))


def _passes_eleven_test(digits: str) -> bool:
    weights = [9, 8, 7, 6, 5, 4, 3, 2, -1]

    return sum(int(digit) * weight for digit, weight in zip(digits, weights)) % 11 == 0


def _decode(segment: str) -> dict[str, object]:
    value = json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
    if not isinstance(value, dict):
        raise ValueError("JWT segment is not an object")

    return cast(dict[str, object], value)


def _json_or_empty(response: requests.Response) -> dict[str, object]:
    try:
        value = response.json()
    except ValueError:
        return {}

    return cast(dict[str, object], value) if isinstance(value, dict) else {}
