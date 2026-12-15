import os
from collections.abc import Generator, Iterator

import pluggy
import pytest
import requests
from playwright.sync_api import Page

from helpers.config import BROWSER_TIMEOUT, Environment, load_environment, load_local_env, required_env
from helpers.tokens import TokenClient
from helpers.traceability import apply_registers

# Before the options below, so DVA_TEST_ENV can come from local.env too.
load_local_env()


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--env",
        action="store",
        choices=("o", "t", "a"),
        default=os.getenv("DVA_TEST_ENV"),
        help="DVA environment: o, t, or a (can also be set with DVA_TEST_ENV)",
    )


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    apply_registers(items)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item) -> Generator[None, pluggy.Result[pytest.TestReport], None]:
    """A qualification run is evidence: a skipped qualification test fails instead of passing silently."""
    outcome = yield
    report = outcome.get_result()

    selected = "qualification" in (item.config.option.markexpr or "")

    if report.skipped and selected and item.get_closest_marker("qualification"):
        reason = report.longrepr[2].removeprefix("Skipped: ") if isinstance(report.longrepr, tuple) else report.longrepr
        report.outcome = "failed"
        report.longrepr = f"Qualification evidence skipped: {reason}"


@pytest.fixture(scope="session")
def environment(request: pytest.FixtureRequest) -> Environment:
    code = request.config.getoption("--env")

    if not code:
        pytest.fail("Select an environment with --env o, --env t, or --env a")

    return load_environment(code)


@pytest.fixture
def page(page: Page) -> Page:
    page.set_default_timeout(BROWSER_TIMEOUT * 1000)
    page.set_default_navigation_timeout(BROWSER_TIMEOUT * 1000)
    return page


@pytest.fixture(scope="session")
def http_session(environment: Environment) -> Iterator[requests.Session]:
    with requests.Session() as session:
        session.verify = environment.ca_bundle or True
        yield session


@pytest.fixture(scope="session")
def mtls_session(environment: Environment) -> Iterator[requests.Session]:
    """A session that presents the PGO test client certificate."""
    with requests.Session() as session:
        session.verify = environment.ca_bundle or True
        session.cert = (required_env("CLIENT_CERT_PATH"), required_env("CLIENT_KEY_PATH"))
        yield session


@pytest.fixture(scope="session")
def token_client(mtls_session: requests.Session, environment: Environment) -> TokenClient:
    return TokenClient(mtls_session, environment)
