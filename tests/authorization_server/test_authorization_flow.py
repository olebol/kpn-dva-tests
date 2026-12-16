from playwright.sync_api import Page

from helpers.authorization import cancel_authorization, complete_authorization
from helpers.config import Environment
from helpers.tokens import TokenClient
from helpers.traceability import case_id


@case_id("AUTH-FLOW-001")
def test_tvs_login_reaches_consent_and_one_time_code(page: Page, environment: Environment):
    code, _ = complete_authorization(page, environment, profile="1")

    assert code


@case_id("AUTH-FLOW-002")
def test_authorization_can_be_cancelled(page: Page, environment: Environment):
    values = cancel_authorization(page, environment)

    assert values.get("error") == "access_denied"
    assert "code" not in values


@case_id("AUTH-FLOW-003")
def test_one_time_consent_exchanges_code_for_bearer_token(
    page: Page, environment: Environment, token_client: TokenClient
):
    code, correlation_id = complete_authorization(page, environment, profile="1")

    response = token_client.redeem(code, correlation_id)
    assert response.status_code == 200, (
        f"Token exchange returned HTTP {response.status_code} "
        f"(Content-Type: {response.headers.get('Content-Type', 'unknown')})"
    )
    tokens = response.json()
    fields = set(tokens)

    # Assert on field names only: pytest prints the container of a failed membership check.
    assert tokens.get("token_type") == "Bearer"
    assert tokens.get("expires_in") == 900
    assert "access_token" in fields
    assert "refresh_token" not in fields
