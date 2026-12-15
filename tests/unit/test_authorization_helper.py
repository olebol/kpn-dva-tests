# pyright: reportPrivateUsage=false

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

from helpers import authorization


LOGIN_FORM = """
<select name="authentication[test_zekerheidsniveau]"><option value="25">25</option></select>
<input name="authentication[username]">
<input name="authentication[password]" type="password">
<button onclick="document.body.dataset.submitted = 'yes'">Inloggen</button>
"""


def _show_page(page: Page, html: str) -> None:
    page.route("https://digid.nl/", lambda route: route.fulfill(content_type="text/html", body=html))
    page.goto("https://digid.nl/")


def test_waits_for_delayed_digid_choice(page: Page) -> None:
    page.set_default_timeout(300)
    _show_page(
        page,
        f"""
        <body><script>
        setTimeout(() => {{
            const button = document.createElement('button');
            button.textContent = 'Ik wil een betrouwbaarheidsniveau testen';
            button.onclick = () => setTimeout(() => {{ document.body.innerHTML = `{LOGIN_FORM}`; }}, 500);
            document.body.appendChild(button);
        }}, 200);
        </script></body>
        """,
    )

    authorization._complete_digid_login(page, "synthetic-user", "synthetic-password")

    assert page.locator("body").get_attribute("data-submitted") == "yes"


def test_accepts_direct_digid_login_form(page: Page) -> None:
    _show_page(page, f'<body><span hidden>Ik wil een betrouwbaarheidsniveau testen</span>{LOGIN_FORM}</body>')

    authorization._complete_digid_login(page, "synthetic-user", "synthetic-password")

    assert page.locator("body").get_attribute("data-submitted") == "yes"


def test_missing_digid_controls_fail_within_readiness_timeout(page: Page, monkeypatch: pytest.MonkeyPatch) -> None:
    _show_page(page, "<body>No login controls</body>")
    monkeypatch.setattr(authorization, "DIGID_READY_TIMEOUT_MS", 300)

    with pytest.raises(PlaywrightTimeoutError):
        authorization._complete_digid_login(page, "synthetic-user", "synthetic-password")


def test_technical_page_check_does_not_wait_for_body_during_navigation(page: Page) -> None:
    page.set_default_timeout(300)
    page.evaluate("document.body.remove()")

    authorization._fail_on_technical_page(page)

    page.set_content("<body>Technische storing</body>")
    with pytest.raises(pytest.fail.Exception, match="TVS technical error"):
        authorization._fail_on_technical_page(page)


def test_wait_retries_only_destroyed_navigation_context(page: Page) -> None:
    attempts = 0

    def condition() -> bool:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise PlaywrightError("Execution context was destroyed")
        return True

    assert authorization._wait_until(page, condition, seconds=1)

    def unexpected_error() -> bool:
        raise PlaywrightError("Unexpected browser error")

    with pytest.raises(PlaywrightError, match="Unexpected browser error"):
        authorization._wait_until(page, unexpected_error, seconds=1)
