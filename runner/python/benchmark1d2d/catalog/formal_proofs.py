"""FloodLean formal proofs of case reference solutions (the 'Reference proved' badge).

``test_catalog/formal_proofs.json`` pins one FloodLean commit and the Tier A verification run
for it. A case gets a badge only while that run's recorded conclusion is ``success``; the badge
says the case's *reference solution* is machine-checked in Lean 4, and nothing about any solver.

Standard library only, so ``tools/validate_catalog.py`` can import it without numpy.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REGISTRY = Path("test_catalog") / "formal_proofs.json"
SCHEMA = "benchmark1d2d/formal_proofs/1"
_SHA = re.compile(r"^[0-9a-f]{40}$")
_CASE = re.compile(r"^[A-Z0-9]+-[A-Z0-9]+$")
_MODULE = re.compile(r"^[A-Za-z0-9_]+$")
_RUN = re.compile(r"^https://github\.com/[^/]+/[^/]+/actions/runs/\d+(/job/\d+)?$")


def load(root: Path) -> dict[str, Any] | None:
    path = Path(root) / REGISTRY
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def verified(data: dict[str, Any] | None) -> bool:
    """True only when the pinned commit's Tier A verification run passed."""
    return bool(data) and ((data.get("floodlean") or {}).get("tier_a") or {}).get("conclusion") == "success"


def proof_url(data: dict[str, Any], module: str) -> str:
    fl = data["floodlean"]
    return f"{fl['repository']}/blob/{fl['commit']}/{fl['domain']}/Challenge/{module}.lean"


def statements_url(data: dict[str, Any]) -> str:
    fl = data["floodlean"]
    return f"{fl['repository']}/blob/{fl['commit']}/{fl['domain']}/README.md#formalized-cases"


def limits_url(data: dict[str, Any]) -> str:
    fl = data["floodlean"]
    return f"{fl['repository']}/blob/{fl['commit']}/{fl['domain']}/README.md#what-lean-does-not-prove-domainsbenchmark1d2d"


def badges(data: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Short case id -> entry (with ``url``), or {} when the Tier A run has not passed."""
    if not verified(data):
        return {}
    out = {}
    for e in data.get("cases") or []:
        out[e["case"]] = {**e, "url": proof_url(data, e["module"])}
    return out


def validate(data: Any, case_ids: dict[str, str]) -> tuple[list[str], list[str]]:
    """Check the registry. ``case_ids`` maps short id (A1F-020) -> reference kind. Returns (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(data, dict):
        return ["registry is not a JSON object"], warnings
    if data.get("schema") != SCHEMA:
        errors.append(f"schema must be {SCHEMA!r}")
    fl = data.get("floodlean")
    if not isinstance(fl, dict):
        return errors + ["missing 'floodlean' object"], warnings
    if not str(fl.get("repository", "")).startswith("https://github.com/"):
        errors.append("floodlean.repository must be a https://github.com/ URL")
    if not _SHA.match(str(fl.get("commit", ""))):
        errors.append("floodlean.commit must be a full 40-character commit SHA (a permanent link, not a branch or PR)")
    if not str(fl.get("domain", "")).startswith("domains/"):
        errors.append("floodlean.domain must be a path under domains/")
    ta = fl.get("tier_a")
    if not isinstance(ta, dict):
        errors.append("missing floodlean.tier_a")
    else:
        for k in ("run_url", "job_url"):
            if not _RUN.match(str(ta.get(k, ""))):
                errors.append(f"floodlean.tier_a.{k} must be a GitHub Actions run or job URL")
        if ta.get("conclusion") not in ("success", "failure", "pending"):
            errors.append("floodlean.tier_a.conclusion must be success, failure or pending")
        elif ta["conclusion"] != "success":
            warnings.append(f"Tier A conclusion is {ta['conclusion']!r}: no 'Reference proved' badge is shown")
    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        return errors + ["'cases' must be a non-empty list"], warnings
    seen: set[str] = set()
    for i, e in enumerate(cases):
        where = f"cases[{i}]"
        if not isinstance(e, dict):
            errors.append(f"{where} is not an object")
            continue
        cid = str(e.get("case", ""))
        where = f"cases[{i}] ({cid})"
        if not _CASE.match(cid):
            errors.append(f"{where}: case must be a short id like A1F-020")
        elif cid in seen:
            errors.append(f"{where}: listed twice")
        seen.add(cid)
        if cid and cid not in case_ids:
            errors.append(f"{where}: no such case in test_catalog/")
        elif cid and case_ids[cid] != "analytic":
            errors.append(f"{where}: reference kind is {case_ids[cid]!r}; only analytic references can carry a proof badge")
        if not _MODULE.match(str(e.get("module", ""))):
            errors.append(f"{where}: module must be a Lean module name")
        n = e.get("theorems")
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            errors.append(f"{where}: theorems must be a positive integer")
        for k in ("labels", "proves"):
            if not isinstance(e.get(k), str) or not e[k].strip():
                errors.append(f"{where}: {k} must be a non-empty string")
        for other in e.get("shared_with") or []:
            if other not in {str(x.get("case")) for x in cases if isinstance(x, dict)}:
                errors.append(f"{where}: shared_with names {other}, which is not listed")
    return errors, warnings


def total_theorems(data: dict[str, Any]) -> int:
    """Distinct theorems: a module shared by several cases counts once."""
    by_module: dict[str, int] = {}
    for e in data.get("cases") or []:
        by_module[e["module"]] = e["theorems"]
    return sum(by_module.values())
