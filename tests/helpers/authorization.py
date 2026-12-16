from __future__ import annotations

import secrets
import string
from collections.abc import Callable
from urllib.parse import parse_qs, urlencode, urlparse
from uuid import uuid4

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, Route

from helpers.config import BROWSER_TIMEOUT, Environment, required_env

CONSENT_PATH = "/2.1.1/medmij/toestemmingsverklaring.csp"
DIGID_READY_TIMEOUT_MS = 10_000

# Synthetic values that no environment registers or issues.
UNREGISTERED_CLIENT_ID = "unregistered.example.invalid"
UNTRUSTED_REDIRECT_URI = "https://untrusted.example.invalid/oauth/callback"
UNKNOWN_CREDENTIAL = "kpn-dva-tests-unknown-credential"


def authorization_parameters(environment: Environment) -> dict[str, str]:
    """A valid authorization request with a fresh state and fresh correlation IDs."""
    return {
        "response_type": "code",
        "client_id": environment.client_id,
        "redirect_uri": environment.redirect_uri,
        "scope": environment.scope,
        "state": "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(128)),
        "X-Correlation-ID": str(uuid4()),
        "MedMij-Request-ID": str(uuid4()),
    }


def complete_authorization(page: Page, environment: Environment, profile: str, long_lived: bool = False) -> tuple[str, str]:
    """Log in through TVS and DigiD, give consent, and return the code and correlation ID."""
    username = required_env(f"DIGID_{profile}_USERNAME")
    password = required_env(f"DIGID_{profile}_PASSWORD")
    parameters, callback = _start(page, environment)

    page.locator("#digid").click()
    _complete_digid_login(page, username, password)

    page.wait_for_url(f"{environment.login_origin}{CONSENT_PATH}*", timeout=BROWSER_TIMEOUT * 1000)
    page.locator("#pyes" if long_lived else "#ponce").click()

    values = _callback(page, callback, parameters["state"])
    if "error" in values:
        pytest.fail(f"Authorization returned error: {values['error']}")
    if not values.get("code"):
        pytest.fail("Authorization response did not contain a code")

    return values["code"], parameters["X-Correlation-ID"]


def cancel_authorization(page: Page, environment: Environment) -> dict[str, str]:
    """Cancel at TVS and return the callback query."""
    parameters, callback = _start(page, environment)
    page.locator("#backlink").click()

    return _callback(page, callback, parameters["state"])


def _start(page: Page, environment: Environment) -> tuple[dict[str, str], dict[str, str]]:
    parameters = authorization_parameters(environment)
    redirect_uri = parameters["redirect_uri"]
    callback: dict[str, str] = {}

    def record(route: Route, url: str) -> None:
        callback["url"] = url
        route.fulfill(status=200, content_type="text/html", body="<title>Test callback</title>")

    # The client callback is not ours to call. Browsers follow a 302 without consulting
    # routes, so MMAUTH's redirect is captured at its source; direct links are routed too.
    def capture_redirect(route: Route) -> None:
        if not route.request.is_navigation_request():
            route.fallback()
            return
        response = route.fetch(max_redirects=0, timeout=BROWSER_TIMEOUT * 1000)
        location = response.headers.get("location", "")
        if location.startswith(redirect_uri):
            record(route, location)
        else:
            route.fulfill(response=response)

    page.context.route(f"{environment.login_origin}/**", capture_redirect)
    page.context.route(f"{redirect_uri}/**", lambda route: record(route, route.request.url))
    authorization_url = f"{environment.authorize_url}?{urlencode(parameters)}"
    page.goto(authorization_url, wait_until="domcontentloaded")
    _fail_on_technical_page(page)

    return parameters, callback


def _callback(page: Page, callback: dict[str, str], state: str) -> dict[str, str]:
    if not _wait_until(page, lambda: "url" in callback):
        pytest.fail(f"MMAUTH did not redirect to the client: {_safe_url(page.url)}")

    values = {name: value[0] for name, value in parse_qs(urlparse(callback["url"]).query).items()}
    if values.get("state") != state:
        pytest.fail("Callback state does not match the request")

    return values


def _complete_digid_login(page: Page, username: str, password: str) -> None:
    def reached_login_or_consent() -> bool:
        _fail_on_technical_page(page)
        return "digid.nl" in page.url or CONSENT_PATH in page.url

    if not _wait_until(page, reached_login_or_consent):
        pytest.fail(f"TVS did not reach DigiD or consent: {_safe_url(page.url)}")

    if CONSENT_PATH in page.url:
        return

    test_login = page.get_by_text("Ik wil een betrouwbaarheidsniveau testen", exact=False)
    assurance_level = page.locator("select[name='authentication[test_zekerheidsniveau]']")
    test_login.or_(assurance_level).filter(visible=True).first.wait_for(timeout=DIGID_READY_TIMEOUT_MS)
    if test_login.is_visible():
        test_login.click()
    assurance_level.select_option("25", timeout=DIGID_READY_TIMEOUT_MS)
    page.locator("input[name='authentication[username]']").fill(username)
    page.locator("input[name='authentication[password]']").fill(password)
    page.get_by_role("button", name="Inloggen").click()


def _wait_until(page: Page, condition: Callable[[], bool], seconds: int = BROWSER_TIMEOUT) -> bool:
    """Poll a condition while Playwright keeps handling routes and navigation."""
    for _ in range(seconds * 2):
        try:
            if condition():
                return True
        except PlaywrightError as error:
            # Navigation can replace the document while the condition reads it.
            if "Execution context was destroyed" not in str(error):
                raise
        page.wait_for_timeout(500)

    return False


def _fail_on_technical_page(page: Page) -> None:
    body = " ".join(" ".join(page.locator("body").all_inner_texts()).split())
    if "Technische storing" in body or "technical problem" in body.lower():
        pytest.fail(f"TVS technical error at {_safe_url(page.url)}")


def _safe_url(url: str) -> str:
    """Drop the query string: TVS and callback URLs carry SAML artifacts, codes, and state."""
    parsed = urlparse(url)

    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


