"""Case IDs and the registers that own them.

A test carries only its case ID. The prefix names the owning register:

- AUTH: MedMij RTM evidence, marked `qualification`;
- LOC: KPN DVA local policy, marked `local_policy`;
- REG: a recorded defect, marked `regression`.

A regression record can also reference AUTH and LOC cases; those cases are marked `regression` too.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

ROOT = Path(__file__).parents[2]
RTM_PATH = ROOT / "docs" / "requirements" / "medmij-2.6.rtm.yaml"
POLICY_PATH = ROOT / "docs" / "requirements" / "local-policy.yaml"
REGRESSION_PATH = ROOT / "docs" / "requirements" / "regressions.yaml"
SMOKE_PATH = ROOT / "tests" / "smoke"
UNIT_PATH = ROOT / "tests" / "unit"

CASE_ID = re.compile(r"^(AUTH|LOC|REG)-[A-Z]+-\d{3}$")
OWNERS = {"AUTH": RTM_PATH.name, "LOC": POLICY_PATH.name, "REG": REGRESSION_PATH.name}


def case_id(value: str) -> pytest.MarkDecorator:
    if not CASE_ID.fullmatch(value):
        raise ValueError(f"Invalid case ID: {value!r}")

    return pytest.mark.case_id(value)


@dataclass
class Registers:
    rtm: dict[str, Any]
    evidence: dict[str, set[str]] = field(default_factory=dict[str, set[str]])
    policies: dict[str, set[str]] = field(default_factory=dict[str, set[str]])
    regressions: dict[str, set[str]] = field(default_factory=dict[str, set[str]])

    @property
    def owned(self) -> set[str]:
        return {*self.evidence, *self.policies, *(case for case in self.regressions if case.startswith("REG-"))}

    @property
    def listed(self) -> set[str]:
        return {*self.evidence, *self.policies, *self.regressions}


def load_registers() -> Registers:
    """Read all registers; raise pytest.UsageError with every inconsistency found."""
    registers = Registers(_read(RTM_PATH))
    errors = _load_rtm(registers) + _load_policies(registers) + _load_regressions(registers)

    if errors:
        raise pytest.UsageError("Register validation failed:\n- " + "\n- ".join(errors))

    return registers


def apply_registers(items: list[pytest.Item]) -> None:
    """Check each collected case against its owning register and add the register's markers."""
    registers = load_registers()
    definitions: dict[str, str] = {}
    errors: list[str] = []

    for item in items:
        marker = item.get_closest_marker("case_id")
        if marker is None:
            if not any(item.path.is_relative_to(path) for path in (SMOKE_PATH, UNIT_PATH)):
                errors.append(f"{item.nodeid} needs @case_id(...)")
            continue

        # Parametrized cases of one test function share their case ID.
        case = str(marker.args[0])
        definition = item.nodeid.partition("[")[0]
        if definitions.setdefault(case, definition) != definition:
            errors.append(f"Duplicate case ID {case}: {definitions[case]} and {definition}")

        if case not in registers.owned:
            errors.append(f"{case} ({item.nodeid}) is not listed in {OWNERS[case.split('-')[0]]}")

        if case in registers.evidence:
            item.add_marker("qualification")
        if case in registers.policies:
            item.add_marker("local_policy")
        if case in registers.regressions:
            item.add_marker("regression")

    if errors:
        raise pytest.UsageError("Case validation failed:\n- " + "\n- ".join(errors))


def _load_rtm(registers: Registers) -> list[str]:
    rtm = registers.rtm
    requirements: set[str] = set()
    errors: list[str] = []

    if rtm.get("review_status") != "reviewed":
        errors.append(f"{RTM_PATH.name}: review_status must be reviewed")

    for row in _rows(rtm, "requirements"):
        requirement = row.get("requirement_id")
        if not isinstance(requirement, str) or requirement in requirements:
            errors.append(f"{RTM_PATH.name}: missing or duplicate requirement_id {requirement}")
        requirements.add(str(requirement))

        evidence = cast(dict[str, Any], row.get("evidence") or {})
        kind = evidence.get("kind")
        applicable = row.get("applicability") == "applicable"
        cases = _case_ids(evidence, "AUTH", f"{RTM_PATH.name} {requirement}", errors)

        if applicable and kind not in {"automated", "manual"}:
            errors.append(f"{requirement} has no automated or manual evidence plan")
        if not applicable and kind != "not_applicable":
            errors.append(f"{requirement} is not applicable but has {kind} evidence")
        if (kind == "automated") != bool(cases):
            errors.append(f"{requirement}: only automated evidence lists case_ids, and it needs at least one")
        if kind == "manual" and not evidence.get("procedure"):
            errors.append(f"{requirement} has no manual procedure")

        for case in cases:
            registers.evidence.setdefault(case, set()).add(str(requirement))

    return errors


def _load_policies(registers: Registers) -> list[str]:
    errors: list[str] = []

    for row in _rows(_read(POLICY_PATH), "policies"):
        policy = row.get("policy_id")
        if row.get("status") not in {"proposed", "decided"} or not row.get("rationale"):
            errors.append(f"{POLICY_PATH.name} {policy} needs a status (proposed or decided) and a rationale")

        for case in _case_ids(row, "LOC", f"{POLICY_PATH.name} {policy}", errors):
            registers.policies.setdefault(case, set()).add(str(policy))

    return errors


def _load_regressions(registers: Registers) -> list[str]:
    errors: list[str] = []

    for row in _rows(_read(REGRESSION_PATH), "regressions"):
        ticket = row.get("ticket")
        source = f"{REGRESSION_PATH.name} {ticket}"
        cases = _case_ids(row, None, source, errors)
        if not ticket or not row.get("symptom") or not cases:
            errors.append(f"{source} needs a ticket, a symptom and case_ids")

        # A defect counts as MedMij coverage only where the RTM already says so.
        for requirement in cast(list[str], row.get("related_requirements") or []):
            if not any(requirement in registers.evidence.get(case, set()) for case in cases):
                errors.append(f"{source}: {requirement} lists none of {', '.join(cases)} as evidence")

        for case in cases:
            registers.regressions.setdefault(case, set()).add(str(ticket))

    return errors


def _case_ids(row: dict[str, Any], prefix: str | None, source: str, errors: list[str]) -> list[str]:
    cases = [str(case) for case in cast(list[object], row.get("case_ids") or [])]

    for case in cases:
        if not CASE_ID.fullmatch(case) or (prefix and not case.startswith(f"{prefix}-")):
            errors.append(f"{source}: invalid case ID {case} (expected {prefix or 'AUTH, LOC or REG'}-AREA-000)")

    return cases


def _rows(document: dict[str, Any], key: str) -> list[dict[str, Any]]:
    rows = document.get(key)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in cast(list[object], rows)):
        raise pytest.UsageError(f"'{key}' must be a list of mappings")

    return cast(list[dict[str, Any]], rows)


def _read(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as file:
        document = yaml.safe_load(file)

    if not isinstance(document, dict):
        raise pytest.UsageError(f"{path} must contain a mapping")

    return cast(dict[str, Any], document)
