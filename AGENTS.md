# Agent entry point

This repository contains tests for the KPN DVA/HEX deployment. Deployment
manifests live in the sibling `hex-dva-300-cicd` repository.

## Read first

- `README.md` for commands and repository boundaries.
- `docs/test-plan.md` for scope, case IDs and registers, and open work.

## Rules

- Write concise, clear, maintainable code and documentation. Use standard
  conventions and established project patterns. State the point directly;
  avoid filler, repetition, vague phrasing, and AI word soup. Prefer a small,
  obvious solution over unnecessary abstraction.
- Keep documentation compact and easy to correct:
  - one fact in one place; link instead of repeating it;
  - use short bullet lists or tables, not long narrative;
  - label facts by evidence type;
  - keep status current by replacing stale text, not appending history;
  - omit background unless it changes a test or decision.
- Keep changes focused on test code, test tooling, fixtures, and test docs.
- Do not modify deployment manifests from this repository.
- Never commit credentials, private keys, certificates, tokens, patient data,
  DigiD data, HAR files, or `.env` files. Use synthetic values and environment
  variables.
- Never target production.
- Do not disable TLS verification in committed configuration.
- Do not claim MedMij conformance from reachability or smoke-test results alone.
- Treat authorization codes, tokens, certificates, and healthcare identifiers
  as sensitive; do not print them in logs or reports.
- Do not guess missing endpoints, scopes, selectors, certificates, or
  environment facts. Preserve `TODO(Qn)` markers and ask for the required
  human or network input.

## Validation

Run `python scripts/check_rtm.py --offline` after any test or register change.
Commands for live runs are in `README.md`.

Code comments describe a logic block, not each line. Separate logic blocks
with a blank line.

There is no implicit environment default. Live tests require explicit
environment access and may have external side effects; say what was or was not
run.

## Evidence

Distinguish repository facts, test results, live observations, documented
external requirements, inferences, and unknowns. Include the environment and
command for live or test-verified claims.
