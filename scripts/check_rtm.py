#!/usr/bin/env python3
"""Check that every case listed in a register has a test, and that the RTM matches the official MedMij sources."""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from helpers.traceability import Registers, load_registers  # noqa: E402

SOURCE_PATTERNS = {
    "authorization-interface": r"core\.authint\.\d{3}",
    "token-interface": r"core\.tknint\.\d{3}",
    "verantwoordelijkheden-core": r"core\.(?:autorisatie|beveiliging)\.\d{3}",
}
MONTHS = (
    "januari februari maart april mei juni juli augustus september oktober november december"
).split()


class CaseCollector:
    def __init__(self) -> None:
        self.case_ids: set[str] = set()

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        for item in session.items:
            if marker := item.get_closest_marker("case_id"):
                self.case_ids.add(str(marker.args[0]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="skip the official MedMij sources")
    args = parser.parse_args()

    # Collecting runs the same register checks as every pytest run, on the full test tree.
    collector = CaseCollector()
    if pytest.main(["--collect-only", "-qq", "-p", "no:cacheprovider", str(ROOT / "tests")], plugins=[collector]):
        print("Collection failed; see the pytest output above.", file=sys.stderr)
        return 1

    registers = load_registers()
    errors = [f"{case} is listed in a register but no test has it" for case in sorted(registers.listed - collector.case_ids)]
    if not args.offline:
        errors += _check_sources(registers)

    if errors:
        print("Register validation failed:\n- " + "\n- ".join(errors), file=sys.stderr)
        return 1

    print(f"Registers match {len(collector.case_ids)} cases" + ("." if args.offline else " and the official sources."))
    return 0


def _check_sources(registers: Registers) -> list[str]:
    standard: dict[str, Any] = registers.rtm["standard"]
    major, minor, patch = (int(part) for part in str(standard["version"]).split("."))
    errors: list[str] = []

    releases = re.findall(rf"changelog-versie-{major}-{minor}-(\d+)", _fetch(standard["release_index_url"]))
    if not releases:
        errors.append(f"MedMij {major}.{minor} release index lists no patch versions")
    elif (latest := max(map(int, releases))) != patch:
        errors.append(f"RTM pins {standard['version']}, latest visible release is {major}.{minor}.{latest}")

    year, month, day = (int(part) for part in str(standard["published_at"]).split("-"))
    changelog = _fetch(standard["changelog_url"])
    if f"Changelog versie {standard['version']}" not in changelog:
        errors.append(f"Changelog page no longer identifies release {standard['version']}")
    if f"{day} {MONTHS[month - 1]} {year}" not in changelog:
        errors.append(f"Changelog publication date no longer matches {standard['published_at']}")

    by_source: dict[str, set[str]] = {}
    for row in registers.rtm["requirements"]:
        by_source.setdefault(row["source_url"].split("#")[0], set()).add(row["requirement_id"])

    for name, pattern in SOURCE_PATTERNS.items():
        url = next((source for source in by_source if source.rstrip("/").endswith(f"/{name}")), None)
        if url is None:
            errors.append(f"RTM has no source page for {name}")
            continue

        official, local = set(re.findall(pattern, _fetch(url))), by_source[url]
        if missing := sorted(official - local):
            errors.append(f"{name} is missing official IDs: {', '.join(missing)}")
        if stale := sorted(local - official):
            errors.append(f"{name} has IDs not found at the official source: {', '.join(stale)}")

    return errors


def _fetch(url: str) -> str:
    with urlopen(Request(url, headers={"User-Agent": "KPN-DVA-RTM-validator/1.0"}), timeout=30) as response:
        return html.unescape(response.read().decode("utf-8"))


if __name__ == "__main__":
    raise SystemExit(main())
