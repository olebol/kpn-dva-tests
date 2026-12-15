from collections.abc import Callable

import pytest
import requests

from helpers.authorization import UNKNOWN_CREDENTIAL
from helpers.config import Environment
from helpers.tokens import TokenClient, error_code, is_rejected
from helpers.traceability import case_id

Exchange = Callable[[TokenClient, str, str], requests.Response]

CORRELATION_ID = "00000000-0000-4000-8000-000000000002"


@case_id("AUTH-TOKEN-001")
def test_unsupported_grant_is_rejected_without_token(token_client: TokenClient, environment: Environment):
    response = token_client.request(
        CORRELATION_ID,
        grant_type="password",
        username="synthetic",
        password="synthetic",
        client_id=environment.client_id,
    )

    assert is_rejected(response), f"Password grant returned HTTP {response.status_code} without a rejection"
    assert error_code(response) in {"unsupported_grant_type", "invalid_grant", "invalid_request"}


@pytest.mark.parametrize(
    "exchange", [TokenClient.redeem, TokenClient.refresh], ids=["unknown-code", "unknown-refresh-token"]
)
@case_id("AUTH-TOKEN-002")
def test_unknown_grant_is_rejected_without_token(token_client: TokenClient, exchange: Exchange):
    response = exchange(token_client, UNKNOWN_CREDENTIAL, CORRELATION_ID)

    assert is_rejected(response), f"Unknown grant returned HTTP {response.status_code} without a rejection"
    assert error_code(response) == "invalid_grant"
