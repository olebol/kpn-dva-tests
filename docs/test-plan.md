# DVA test plan

Owner: Ole
Baseline: MedMij 2.6.1

## Goal

One pytest and Playwright suite for the public KPN DVA endpoints on `o`
(development), `t` (test) and `a` (acceptance). It gives regression and
qualification evidence. A passing run is not a MedMij conformance claim.
Production is out of scope.

## Principles

- The official MedMij 2.6.1 pages and RTM IDs are the source of truth. Do not
  derive requirement IDs from Katalon case names.
- Test public endpoints only. Normal runs need no cluster access.
- Run manually over VPN first. Automation wraps the same command later.
- Keep codes and tokens in memory. Never commit credentials, tokens,
  certificates, patient data or HAR files.

## Suites

| Suite | Selection | Purpose |
|---|---|---|
| `smoke` | `tests/smoke` | public pages, TLS, mTLS route |
| `unit` | `tests/unit` | local checks of test-suite helpers |
| `authorization` | `tests/authorization_server` | authorize, TVS login, consent, token, refresh, negatives |
| `qualification` | marker from the RTM | MedMij evidence; run on `a` |
| `regression` | marker from `regressions.yaml` | fixed and open bugs; run on `t` |

Select a suite by path or with `-m`; see the [README](../README.md#run).

Markers are added at collection from the registers, never by hand.

## Traceability

Each case ID has one owning register:

| Prefix | Register | Marker |
|---|---|---|
| `AUTH-` | [`medmij-2.6.rtm.yaml`](requirements/medmij-2.6.rtm.yaml) | `qualification` |
| `LOC-` | [`local-policy.yaml`](requirements/local-policy.yaml) | `local_policy` |
| `REG-` | [`regressions.yaml`](requirements/regressions.yaml) | `regression` |

A regression record can also list `AUTH-` and `LOC-` cases. Its
`related_requirements` may only name RTM rows that already list one of those
cases.

Every applicable RTM row has automated evidence, a manual procedure, or an
approved not-applicable decision. Partial automated evidence lists the rest
under `remaining`.

Checks:

1. Collection fails when a test outside `tests/smoke` and `tests/unit` lacks a case ID, when
   a case ID is duplicated, or when its register does not list it.
2. Collection fails on a malformed register.
3. `check_rtm.py --offline` also fails when a register lists a case without a
   test.
4. `check_rtm.py` without `--offline` also checks the pinned IDs and release
   against the official MedMij pages.

## Reporting

Each run writes `out/junit.xml` and screenshots of failed browser tests to
`out/playwright/`. A skipped qualification test counts
as failed.

Playwright tracing and video are off because they capture DigiD credentials,
SAML artifacts, codes and tokens. Enable them only locally while debugging
(`--tracing=retain-on-failure`) and delete the output afterwards. Add JSON or
Jira reporting only when a consumer needs it.

## Open work

- Re-baseline the RTM on MedMij 2.6.2, released 2026-12-08.
- Close the P0 RTM gaps: consent withdrawal, exact scope checks, Delen, and
  transport and client binding.
- Owner decisions on LOC-AUTH-001 (correlation ID format) and LOC-AUTH-002
  (no token paths on the login host).
- Resource suite: mTLS, token and scope checks, headers, FHIR behaviour and
  patient isolation, one gegevensdienst at a time.
- Real-code FLOW tests need a working TVS and one DigiD profile per test
  (`DIGID_1` to `DIGID_5`) so that one consent does not cancel another.
- A VPN-capable CI runner with a secret store and a release identifier.

## Risks

- Login UI changes at TVS or DigiD make browser tests flaky.
- Real backends make data results nondeterministic.
- Smoke availability is not functional or MedMij evidence.

## Sources

- Deployment: [`hex-dva-300-cicd`](https://github.com/KPN-HEX/hex-dva-300-cicd)
- Scenarios: [Katalon-Medmij](https://github.com/ItzosNL/Katalon-Medmij)
- Specification: [MedMij Afsprakenstelsel](https://afsprakenstelsel.medmij.nl/)
- Test material: [Nictiz-testscripts](https://github.com/Nictiz/Nictiz-testscripts)
