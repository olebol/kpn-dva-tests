from urllib.parse import parse_qs, urlparse

import requests

from helpers.authorization import (
    UNREGISTERED_CLIENT_ID,
    UNTRUSTED_REDIRECT_URI,
    authorization_parameters,
)
from helpers.config import TIMEOUT, Environment
from helpers.traceability import case_id

UNKNOWN_PROVIDER_SCOPE = "kpn-dva-tests-unknown-provider"
SCOPE_ERRORS = frozenset({"invalid_request", "invalid_scope"})


@case_id("AUTH-AUTH-001")
def test_missing_client_id_shows_error_without_redirect(http_session: requests.Session, environment: Environment):
    response = _authorize(http_session, environment, client_id=None, redirect_uri=UNTRUSTED_REDIRECT_URI)

    _assert_error_page_without_redirect(response)


@case_id("AUTH-AUTH-002")
def test_unknown_client_id_shows_error_without_redirect(http_session: requests.Session, environment: Environment):
    response = _authorize(
        http_session, environment, client_id=UNREGISTERED_CLIENT_ID, redirect_uri=UNTRUSTED_REDIRECT_URI
    )

    _assert_error_page_without_redirect(response)


@case_id("AUTH-AUTH-005")
def test_unregistered_redirect_uri_shows_error_without_redirect(
    http_session: requests.Session, environment: Environment
):
    response = _authorize(http_session, environment, redirect_uri=UNTRUSTED_REDIRECT_URI)

    _assert_error_page_without_redirect(response)


@case_id("AUTH-AUTH-003")
def test_missing_state_is_returned_to_client_as_error(http_session: requests.Session, environment: Environment):
    response = _authorize(http_session, environment, state=None)

    _assert_error_redirect_to_client(response, environment)


@case_id("LOC-AUTH-001")
def test_malformed_correlation_ids_are_returned_to_client_as_error(
    http_session: requests.Session, environment: Environment
):
    changes = {"MedMij-Request-ID": "not-a-uuid", "X-Correlation-ID": "not-a-uuid"}
    response = _authorize(http_session, environment, **changes)

    _assert_error_redirect_to_client(response, environment)


@case_id("AUTH-AUTH-006")
def test_unknown_provider_scope_is_returned_to_client_as_error(
    http_session: requests.Session, environment: Environment
):
    response = _authorize(http_session, environment, scope=UNKNOWN_PROVIDER_SCOPE)

    _assert_error_redirect_to_client(response, environment, SCOPE_ERRORS)


@case_id("AUTH-AUTH-007")
def test_multiple_scopes_are_returned_to_client_as_error(http_session: requests.Session, environment: Environment):
    response = _authorize(http_session, environment, scope=f"{environment.scope} {UNKNOWN_PROVIDER_SCOPE}")

    _assert_error_redirect_to_client(response, environment, SCOPE_ERRORS)


def _authorize(http_session: requests.Session, environment: Environment, **changes: str | None) -> requests.Response:
    """Send an authorization request that is valid except for the changes; None omits a parameter."""
    parameters: dict[str, str | None] = {**authorization_parameters(environment), **changes}

    return http_session.get(
        environment.authorize_url,
        params={name: value for name, value in parameters.items() if value is not None},
        allow_redirects=False,
        timeout=TIMEOUT,
    )


def _assert_error_page_without_redirect(response: requests.Response) -> None:
    """Exception 1a: inform the person, never redirect to an unverified client."""
    assert not response.is_redirect, f"Redirected to {urlparse(response.headers['location']).netloc}"
    assert response.status_code in {200, 400, 401, 403}
    assert 'id="digid"' not in response.text, "Request proceeded to login"


def _assert_error_redirect_to_client(
    response: requests.Response, environment: Environment, errors: frozenset[str] = frozenset({"invalid_request"})
) -> None:
    """Exception 1b: return an OAuth error to the registered redirect URI, without a code."""
    assert response.is_redirect, f"Expected error redirect, got HTTP {response.status_code}"

    location = urlparse(response.headers["location"])
    values = parse_qs(location.query)
    assert location.netloc == urlparse(environment.redirect_uri).netloc
    assert values.get("error", [None])[0] in errors
    assert "code" not in values.keys()
