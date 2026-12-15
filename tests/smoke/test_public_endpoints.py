import re

import pytest
import requests
from playwright.sync_api import Page, expect

from helpers.config import TIMEOUT, Environment

ERROR_PAGE = re.compile(r"404 Not Found|502 Bad Gateway|503 Service Unavailable", re.IGNORECASE)


@pytest.mark.parametrize("page", ["AlgemeneVoorwaarden.csp", "toestemmingsverklaring.csp"])
def test_medmij_page_is_served_on_login_origin(http_session: requests.Session, environment: Environment, page: str):
    response = http_session.get(
        f"{environment.login_origin}/medmij/{page}", headers={"Accept": "text/html"}, timeout=TIMEOUT
    )

    assert response.status_code == 200
    assert "text/html" in response.headers.get("content-type", "").lower()
    assert not ERROR_PAGE.search(response.text)


def test_terms_page_renders_in_browser(page: Page, environment: Environment):
    response = page.goto(f"{environment.login_origin}/medmij/AlgemeneVoorwaarden.csp", wait_until="domcontentloaded")

    assert response is not None
    assert response.status == 200
    expect(page).to_have_title(re.compile("Gebruikersvoorwaarden", re.IGNORECASE))


def test_fhir_route_reaches_the_resource_server_over_mtls(mtls_session: requests.Session, environment: Environment):
    response = mtls_session.get(
        f"{environment.api_origin}/fhir/stu3/metadata", headers={"Accept": "application/fhir+json"}, timeout=TIMEOUT
    )

    assert response.status_code in {200, 401, 403}, f"FHIR metadata over mTLS returned HTTP {response.status_code}"
    assert not ERROR_PAGE.search(response.text)
