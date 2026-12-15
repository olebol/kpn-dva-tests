import pytest
from playwright.sync_api import Page

from helpers.authorization import UNREGISTERED_CLIENT_ID, UNTRUSTED_REDIRECT_URI, complete_authorization
from helpers.config import Environment
from helpers.tokens import (
    ALLOWED_JWT_CLAIMS,
    ALLOWED_JWT_HEADER,
    TokenClient,
    entropy_bits,
    has_bsn_like_value,
    is_rejected,
    jwt_parts,
)
from helpers.traceability import case_id

MAX_RESPONSE_SECONDS = 10


@pytest.mark.parametrize(
    "changes",
    [{"redirect_uri": None}, {"redirect_uri": UNTRUSTED_REDIRECT_URI}, {"client_id": UNREGISTERED_CLIENT_ID}],
    ids=["redirect-uri-missing", "redirect-uri-changed", "client-id-changed"],
)
@case_id("AUTH-FLOW-004")
def test_code_is_bound_to_client_and_redirect_uri(
    page: Page, environment: Environment, token_client: TokenClient, changes: dict[str, str | None]
):
    code, correlation_id = complete_authorization(page, environment, profile="2")

    response = token_client.redeem(code, correlation_id, **changes)

    assert is_rejected(response), f"Unbound redemption returned HTTP {response.status_code} without a rejection"


@case_id("AUTH-FLOW-005")
def test_code_cannot_be_redeemed_twice(page: Page, environment: Environment, token_client: TokenClient):
    code, correlation_id = complete_authorization(page, environment, profile="3")

    first = token_client.redeem(code, correlation_id)
    second = token_client.redeem(code, correlation_id)

    assert first.status_code == 200
    assert is_rejected(second), f"Replayed code returned HTTP {second.status_code} without a rejection"


@case_id("AUTH-FLOW-006")
def test_long_lived_consent_rotates_refresh_tokens(page: Page, environment: Environment, token_client: TokenClient):
    code, correlation_id = complete_authorization(page, environment, profile="4", long_lived=True)
    issued = token_client.redeem(code, correlation_id)
    tokens = issued.json()
    assert issued.status_code == 200
    assert issued.elapsed.total_seconds() < MAX_RESPONSE_SECONDS
    assert "refresh_token" in set(tokens), "Long-lived consent did not issue a refresh token"

    old_refresh_token = str(tokens["refresh_token"])
    stolen = token_client.refresh(old_refresh_token, correlation_id, client_id=UNREGISTERED_CLIENT_ID)
    assert is_rejected(stolen), f"Refresh for another client returned HTTP {stolen.status_code}"

    rotated = token_client.refresh(old_refresh_token, correlation_id)
    new_tokens = rotated.json()
    assert rotated.status_code == 200
    assert rotated.elapsed.total_seconds() < MAX_RESPONSE_SECONDS
    assert {"access_token", "refresh_token"} <= set(new_tokens)
    # Compare into booleans so a failure never prints a token.
    same_access_token = new_tokens["access_token"] == tokens["access_token"]
    same_refresh_token = new_tokens["refresh_token"] == old_refresh_token
    assert not same_access_token, "Refresh reissued the same access token"
    assert not same_refresh_token, "Refresh did not rotate the refresh token"

    replayed = token_client.refresh(old_refresh_token, correlation_id)
    assert is_rejected(replayed), f"Old refresh token still worked: HTTP {replayed.status_code}"


@case_id("AUTH-FLOW-007")
def test_issued_token_has_only_allowed_properties(page: Page, environment: Environment, token_client: TokenClient):
    code, correlation_id = complete_authorization(page, environment, profile="5")
    response = token_client.redeem(code, correlation_id)
    tokens = response.json()
    assert response.status_code == 200
    assert response.elapsed.total_seconds() < MAX_RESPONSE_SECONDS

    # RFC 6749 section 5.1: credentials must not be cached.
    assert "no-store" in response.headers.get("Cache-Control", "").lower()
    assert "application/json" in response.headers.get("Content-Type", "").lower()

    # Reduce credentials to numbers and booleans so a failure never prints them.
    access_token = str(tokens["access_token"])
    code_is_token = access_token == code
    code_bits = entropy_bits(code)
    assert not code_is_token, "Access token equals the authorization code"
    assert code_bits >= 128, "Authorization code is too short to be unguessable"

    scopes = str(tokens.get("scope", "")).split(" ")
    assert all(scopes), "Scope is missing or not a space-separated list"
    assert len(scopes) == len(set(scopes)), "Scope contains duplicate dataservices"

    parts = jwt_parts(access_token)
    if parts is None:
        token_bits = entropy_bits(access_token)
        assert token_bits >= 128, "Opaque access token is too short to be unguessable"
        return

    header, claims = parts
    assert set(header) <= ALLOWED_JWT_HEADER, f"JWT header has extra fields: {sorted(set(header) - ALLOWED_JWT_HEADER)}"
    assert set(claims) <= ALLOWED_JWT_CLAIMS, f"JWT has extra claims: {sorted(set(claims) - ALLOWED_JWT_CLAIMS)}"
    assert str(header.get("alg", "none")).lower() != "none", "JWT is not signed"
    jti_bits = entropy_bits(str(claims.get("jti", "")))
    carries_bsn = has_bsn_like_value(claims)
    assert jti_bits >= 128, "JWT identifier is too short to be unguessable"
    assert not carries_bsn, "JWT carries a BSN-like value"
