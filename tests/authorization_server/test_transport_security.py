import socket
import ssl
from urllib.parse import urlparse

import pytest
import requests

from helpers.authorization import UNKNOWN_CREDENTIAL, UNREGISTERED_CLIENT_ID, UNTRUSTED_REDIRECT_URI
from helpers.config import TIMEOUT, TOKEN_PATH, Environment
from helpers.traceability import case_id

LOGIN_ORIGIN_TOKEN_PATHS = (TOKEN_PATH, "/oauth2/token")
SYNTHETIC_CODE_REQUEST = {
    "grant_type": "authorization_code",
    "code": UNKNOWN_CREDENTIAL,
    "client_id": UNREGISTERED_CLIENT_ID,
    "redirect_uri": UNTRUSTED_REDIRECT_URI,
}


@case_id("AUTH-TLS-001")
def test_login_origin_uses_valid_server_tls(environment: Environment):
    parsed = urlparse(environment.login_origin)
    assert parsed.scheme == "https"
    assert parsed.port in {None, 443}

    context = ssl.create_default_context(cafile=environment.ca_bundle)

    with context.wrap_socket(
        socket.create_connection((parsed.hostname, 443), timeout=10),
        server_hostname=parsed.hostname,
    ) as connection:
        assert connection.version() in {"TLSv1.2", "TLSv1.3"}


@case_id("AUTH-TLS-002")
def test_backchannel_token_endpoint_does_not_issue_without_mtls(
    http_session: requests.Session, environment: Environment
):
    message = ""

    try:
        response = _post_synthetic_code(http_session, environment.token_url)
    except requests.exceptions.SSLError as error:
        response, message = None, str(error)

    if response is None:
        if "CERTIFICATE_VERIFY_FAILED" in message:
            pytest.fail("API server certificate is not trusted; set CA_BUNDLE to the environment CA chain")

        expected = ("handshake failure", "certificate required", "bad record mac", "record layer failure")
        assert any(text in message for text in expected), "Rejected without mTLS, but not by a TLS handshake failure"

        return

    assert response.status_code in {401, 403}
    _assert_no_token(response)


@case_id("AUTH-TLS-003")
def test_login_origin_issues_no_token_without_mtls(http_session: requests.Session, environment: Environment):
    for path in LOGIN_ORIGIN_TOKEN_PATHS:
        _assert_no_token(_post_synthetic_code(http_session, f"{environment.login_origin}{path}"))


@case_id("LOC-AUTH-002")
def test_login_origin_does_not_route_token_paths(http_session: requests.Session, environment: Environment):
    routed: list[str] = []

    for path in LOGIN_ORIGIN_TOKEN_PATHS:
        response = _post_synthetic_code(http_session, f"{environment.login_origin}{path}")
        if response.status_code != 404:
            routed.append(f"{path} -> HTTP {response.status_code}")

    assert not routed, f"Token paths routed on the login origin: {', '.join(routed)}"


@case_id("AUTH-TLS-004")
def test_consent_surface_has_browser_security_headers(http_session: requests.Session, environment: Environment):
    response = http_session.get(f"{environment.login_origin}/medmij/toestemmingsverklaring.csp", timeout=TIMEOUT)

    assert response.status_code == 200
    assert "max-age=" in response.headers.get("strict-transport-security", "")
    assert response.headers.get("x-content-type-options", "").lower() == "nosniff"
    assert response.headers.get("x-frame-options", "").upper() in {"DENY", "SAMEORIGIN"}
    assert "default-src 'self'" in response.headers.get("content-security-policy", "")


def _post_synthetic_code(http_session: requests.Session, url: str) -> requests.Response:
    return http_session.post(url, data=SYNTHETIC_CODE_REQUEST, allow_redirects=False, timeout=TIMEOUT)


def _assert_no_token(response: requests.Response) -> None:
    assert "access_token" not in response.text
    assert "refresh_token" not in response.text
