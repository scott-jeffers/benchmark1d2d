"""The FloodLean 'Reference proved' badge registry (test_catalog/formal_proofs.json)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from benchmark1d2d.catalog import formal_proofs as F

ROOT = Path(__file__).resolve().parents[3]


def _case_kinds() -> dict[str, str]:
    out = {}
    for p in (ROOT / "test_catalog").rglob("manifest.json"):
        m = json.loads(p.read_text(encoding="utf-8"))
        out[m["test_id"].split("_")[0]] = m["reference"]["kind"]
    return out


@pytest.fixture(scope="module")
def data() -> dict:
    d = F.load(ROOT)
    assert d is not None
    return d


def test_registry_is_valid(data):
    errors, warnings = F.validate(data, _case_kinds())
    assert errors == []
    assert warnings == []


def test_counts_match_floodlean_pr2(data):
    # 13 Benchmark1D2D cases, 63 L1 theorems; the SWASHES module is shared by four cases
    assert len(data["cases"]) == 13
    assert F.total_theorems(data) == 63


def test_links_are_pinned_to_the_commit(data):
    url = F.badges(data)["A1F-020"]["url"]
    assert url == ("https://github.com/gpt-cmdr/floodlean/blob/" + data["floodlean"]["commit"]
                   + "/domains/benchmark1d2d/Challenge/A1F020_Belanger.lean")
    assert "/pull/" not in url and "/main/" not in url


@pytest.mark.parametrize("conclusion", ["failure", "pending"])
def test_no_badge_unless_tier_a_passed(data, conclusion):
    d = copy.deepcopy(data)
    d["floodlean"]["tier_a"]["conclusion"] = conclusion
    assert F.badges(d) == {}
    errors, warnings = F.validate(d, _case_kinds())
    assert errors == [] and len(warnings) == 1


def test_rejects_bad_entries(data):
    kinds = _case_kinds()
    d = copy.deepcopy(data)
    d["floodlean"]["commit"] = "main"
    d["cases"].append({"case": "A9Z-999", "module": "X", "theorems": 1, "labels": "X1", "proves": "x"})
    d["cases"].append(dict(d["cases"][0]))
    errors, _ = F.validate(d, kinds)
    joined = "\n".join(errors)
    assert "40-character" in joined
    assert "A9Z-999): no such case" in joined
    assert "listed twice" in joined


def test_rejects_non_analytic_reference(data):
    kinds = dict(_case_kinds())
    kinds["A1F-020"] = "measured"
    errors, _ = F.validate(data, kinds)
    assert any("only analytic references" in e for e in errors)
