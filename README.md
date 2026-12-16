# KPN DVA tests

Internal pytest and Playwright tests for the public KPN DVA (HEX) endpoints on
`o`, `t` and `a`. A passing run is not a MedMij conformance claim. Never run
against production.

Deployment manifests live in
[`hex-dva-300-cicd`](https://github.com/KPN-HEX/hex-dva-300-cicd).

## Setup

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
cp config/local.example.env config/local.env
chmod 600 config/local.env
```

Fill `config/local.env` with the CA bundle, the PGO test client certificate and
key, and the DigiD test identities. Store the certificate and key outside the
repository. CI injects the same variables from its secret store. Never commit
credentials, certificates, tokens or patient data.

## Run

```bash
pytest --env <o|t|a> [selection]
```

| Selection | Runs |
|---|---|
| `tests/smoke` | public pages and the mTLS route |
| `tests/unit` | local tests of test-suite helpers |
| `tests/authorization_server` | authorization server |
| (none) | every test |
| `-m qualification` | MedMij RTM evidence (`AUTH-*` cases) |
| `-m regression` | cases listed in [`regressions.yaml`](docs/requirements/regressions.yaml) |

- There is no default environment.
- `config/environments.toml` defines each environment's API/login origins,
  client ID, redirect URI, and authorization scope.
- HTTP connections time out after 10 seconds, reads after 5 seconds, and browser
  actions and navigation after 5 seconds. The DigiD choice and assurance-level
  selection each have a 10-second readiness limit. Slow environments may fail
  these limits.
- `config/local.env` is read at startup. Variables already set, as in CI, win.
- JUnit XML goes to `out/junit.xml`, failure screenshots to `out/playwright/`.
- `MEDMIJ_BASE_URL` and `LOGIN_BASE_URL` override the API and login origins
  for the whole run.

## Adding tests

Every test outside `tests/smoke` and `tests/unit` needs `@case_id(...)`. The prefix decides the
register that must list it:

| Prefix | Register | Use for |
|---|---|---|
| `AUTH-` | [RTM](docs/requirements/medmij-2.6.rtm.yaml) | MedMij requirement evidence |
| `LOC-` | [Local policy](docs/requirements/local-policy.yaml) | KPN choices MedMij does not require |
| `REG-` | [Regressions](docs/requirements/regressions.yaml) | bugs found outside MedMij |

A regression record may also point at an existing `AUTH-` or `LOC-` case. Mark
a test for an open bug with `@pytest.mark.xfail(strict=True, reason="<ticket>")`
and remove the mark when the fix ships.

## Checks

Run before every commit:

```bash
python scripts/check_rtm.py --offline
```

It collects all tests and fails when a case ID and its register disagree.
Without `--offline` it also compares the RTM with the official MedMij pages.

## Documents

- [Test plan](docs/test-plan.md): scope, case IDs and registers, open work
- [Environment facts](docs/environment-facts.md): observations not in config
- [Environments](config/environments.toml): origins, client and redirect URI
- [MedMij 2.6.1 RTM](docs/requirements/medmij-2.6.rtm.yaml)
- [Local policy](docs/requirements/local-policy.yaml)
- [Regressions](docs/requirements/regressions.yaml)
- [Run results](docs/results/)
