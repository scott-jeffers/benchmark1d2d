"""Pages of the Benchmark1D2D site in the plain-language design.

``build.py`` loads the catalog, score cards and corpus data and calls these
renderers; helpers that already lived in ``build.py`` (markdown, the
server-drawn figures, the inputs and criteria tables) are reached through
``H``, which ``build.main`` sets to the build module.
"""

from __future__ import annotations

import html
import json
import re
import math
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath
from typing import Any

import numpy as np

import review
from benchmark1d2d.scoring import method_v2
from stories import CHECK_NAMES, GROUP_BLURBS, GROUPS, STORIES, VAR_WORDS
from tiles import tile_svg

H: Any = None  # the build module, set by build.main()

SITE_NAME = "Benchmark1D2D"
THEME_ICONS = ('<svg class="i-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>'
               '<svg class="i-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/>'
               '<path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/></svg>')
REPO_URL = "https://github.com/scott-jeffers/benchmark1d2d"
SITE_URL = "https://scott-jeffers.github.io/benchmark1d2d/"
BLOB = REPO_URL + "/blob/master/"
TREE = REPO_URL + "/tree/master/"


def esc(s: object) -> str:
    return html.escape(str(s), quote=True)


# ── solvers ─────────────────────────────────────────────────────────────────
# key, column title, sub-title, what it is (model cards), colour token, kind

SOLVERS: list[dict] = [
    dict(key="demo1d", name="Demo 1D", sub="suite example", kind="suite", color="var(--ink)",
         what="Worked example that ships with the suite: plain, well-understood schemes"),
    dict(key="demo2d", name="Demo 2D", sub="suite example", kind="suite", color="var(--ink)",
         what="Worked example that ships with the suite: first-order finite volume"),
    dict(key="epanet22", name="EPANET 2.2", sub="US EPA", kind="production", color="var(--cat-3)",
         what="EPA EPANET 2.2, the standard water-network solver"),
    dict(key="hecras", name="HEC-RAS 7.0", sub="1D · 2D SWE-ELM", kind="production", color="#7C6A2E",
         what="HEC-RAS 7.0.1 (US Army Corps of Engineers), built and run headless with its default settings; in 2D, its default full shallow-water option (SWE-ELM)"),
    dict(key="hecras-em", name="HEC-RAS 7.0", sub="2D · SWE-EM", kind="production", color="#A0522D",
         what="HEC-RAS 7.0.1 2D with its Eulerian shallow-water option (SWE-EM), which HEC recommends for dam breaks"),
    dict(key="telemac", name="TELEMAC-2D", sub="openTELEMAC 9.1", kind="production", color="#D9622B",
         what="openTELEMAC-2D 9.1.1, run with its default finite-volume settings"),
    dict(key="anuga", name="ANUGA", sub="4.0.1", kind="production", color="#5E548E",
         what="ANUGA 4.0.1 (Geoscience Australia / ANU), default settings on a triangular mesh"),
    dict(key="geoclaw", name="GeoClaw", sub="Clawpack 5.9", kind="production", color="#3D8F9F",
         what="GeoClaw 5.9.2 (Clawpack), with its stock example's settings on a uniform grid"),
    dict(key="lisflood-fv1", name="LISFLOOD-FP", sub="8.3 · FV1", kind="production", color="#155E3B",
         what="LISFLOOD-FP 8.3, first-order finite-volume solver (full shallow-water equations)"),
    dict(key="lisflood-dg2", name="LISFLOOD-FP", sub="8.3 · DG2", kind="production", color="#4F8A3C",
         what="LISFLOOD-FP 8.3, second-order discontinuous Galerkin solver"),
    dict(key="lisflood-acc", name="LISFLOOD-FP", sub="8.3 · ACC", kind="production", color="#B9783A",
         what="LISFLOOD-FP 8.3, the local-inertia solver it is best known for; it leaves out the advection term"),
    dict(key="swmm524", name="EPA SWMM 5.2.4", sub="dynamic wave", kind="production", color="#7A4FA0",
         what="EPA SWMM 5.2.4 with dynamic-wave routing; on the channel tests, the channel is written as one conduit per grid cell"),
    dict(key="openswmm-dw", name="OpenSWMM 6", sub="dynamic wave", kind="production", color="#2E8B8B",
         what="OpenSWMM Engine v6 (HydroCouple's SWMM 6, pre-release) with dynamic-wave routing"),
    dict(key="swmm524-defaults", name="EPA SWMM 5.2.4", sub="dynamic wave · out of the box", kind="production", color="#5B3A80",
         what="EPA SWMM 5.2.4 with dynamic-wave routing and SWMM's own iteration defaults (head tolerance 0.0015 m, 8 trials). The only settings changed are those the case's short conduits make unavoidable: the routing and minimum time steps, and the minimum nodal area on the bump channels"),
    dict(key="swmm524-converged", name="EPA SWMM 5.2.4", sub="dynamic wave · converged iteration", kind="production", color="#A98BC8",
         what="EPA SWMM 5.2.4 as above with its dynamic-wave iteration allowed to converge: HEAD_TOLERANCE 0.00001 m and MAX_TRIALS 20 instead of the harness's 0.0005 m and 8 (review finding F1). Both runs are published: the engine as the harness sets it, and with its iteration converged"),
    dict(key="openswmm-dw-converged", name="OpenSWMM 6", sub="dynamic wave · converged iteration", kind="production", color="#6FBDBD",
         what="OpenSWMM Engine v6 dynamic wave with HEAD_TOLERANCE 0.00001 m and MAX_TRIALS 20 (review finding F1)"),
    dict(key="openswmm-fv", name="OpenSWMM 6", sub="finite volume", kind="production", color="#C2185B",
         what="OpenSWMM Engine v6 with its new explicit finite-volume routing (FLOW_ROUTING FV): one cell per conduit on the channel tests, its default cells per pipe on the drainage networks"),
    dict(key="hydra-uds", name="Hydra", sub="urban drainage", kind="production", color="#1F6F8B",
         what="Hydra 17 (NEER AI, Rust): its urban-drainage engine on the SWMM data model, run through its CLI with default settings"),
    dict(key="hydra-wds", name="Hydra", sub="water distribution", kind="production", color="#4A90A4",
         what="Hydra 17 (NEER AI, Rust): its water-distribution engine on the EPANET data model, run through its CLI with default settings"),
    dict(key="hydronet-fvm", name="HydroNet", sub="finite volume", kind="research", color="#8E3B46",
         what="HydroNet (Penn State) — its differentiable Roe finite-volume solver (Heun RK2, CFL 0.3), the engine inside its FVM-PINN"),
    dict(key="hydronet-pinn", name="HydroNet", sub="FVM-PINN", kind="research", color="#C46B7A",
         what="HydroNet's FVM-PINN neural network, trained per grid with the recipe of its own dam-break example (64×5 network, 5000 Adam epochs)"),
    dict(key="swmm-anuga", name="SWMM + ANUGA", sub="coupled 1D/2D", kind="suite", color="#6B4E9B",
         what="EPA SWMM 5.2.4 pipes coupled to an ANUGA 4.0.1 surface by the suite's own explicit coupler (1 s weir/orifice exchange at the manholes): a worked example of a 1D/2D model, not a product"),
    dict(key="openswmm-2d", name="OpenSWMM 6", sub="coupled 1D/2D", kind="production", color="#0E7C66",
         what="OpenSWMM Engine v6 (pre-release) with its own 1D/2D coupling: a local-inertial 2D surface with each manhole tied to a mesh vertex, run with its defaults; the surface is the case's grid with each square cut into two triangles"),
    dict(key="openswmm-2d-x", name="OpenSWMM 6", sub="coupled 1D/2D · cross mesh", kind="production", color="#5FB3A1",
         what="The same OpenSWMM 6 1D/2D model on a finer-cut mesh: each grid square cut into four triangles by both diagonals (the mesh the suite's ANUGA surface uses)"),
    dict(key="swmm515", name="SWMM 5.1.15", sub="previous release", kind="compat", color="var(--cat-2)",
         what="EPA SWMM 5.1.15, the release before 5.2: on the parity tests compared with SWMM 5.2.4, on the exact tests scored like any other engine"),
    dict(key="wntr", name="WNTR", sub="own hydraulic solver", kind="research", color="#6A8D2F",
         what="WNTR 1.5 (US EPA and Sandia), its own Python solver of the network equations (WNTRSimulator), independent of EPANET's code; Hazen-Williams friction only"),
    dict(key="tsnet", name="TSNet", sub="water hammer · MOC", kind="research", color="#9C4F96",
         what="TSNet 0.3.1 (Xing and Sela 2020), an open-source water-hammer solver: the method of characteristics on an EPANET network"),
    dict(key="basilisk", name="Basilisk", sub="Saint-Venant", kind="research", color="#3B6EA8",
         what="Basilisk (Popinet, basilisk.fr), its second-order well-balanced Saint-Venant solver on a uniform Cartesian grid with its defaults; Manning friction added as the usual semi-implicit term (it has none built in)"),
    dict(key="landlab", name="Landlab", sub="OverlandFlow", kind="research", color="#8A6D3B",
         what="Landlab 2.11 (CSDMS), its OverlandFlow component: the local-inertial 2D flood scheme of de Almeida et al. (2012), written independently in NumPy, with its defaults"),
    dict(key="hecras-pipes", name="HEC-RAS 7.0", sub="pipe networks · 1D/2D", kind="production", color="#5C4B1E",
         what="HEC-RAS 7.0.1 with its own storm-drain pipe networks: nodes, conduits and top inlets joined to a 2D SWE-ELM surface, HEC-RAS's defaults; the network is written into the geometry file headless and HEC-RAS's compute builds its cells. HEC-RAS 7.0.1 leaves the pipe solver's settings out of what it hands its engine for these headless plans, so the suite adds HEC-RAS's defaults and runs the engine again (the run time includes both passes)"),
    dict(key="hecras66", name="HEC-RAS 6.6", sub="previous release", kind="compat", color="#B5A46A",
         what="HEC-RAS 6.6, the release before 7.0, run the same way (1D, and 2D with its default SWE-ELM): kept so a change between versions shows"),
    dict(key="hecras66-em", name="HEC-RAS 6.6", sub="previous release · 2D SWE-EM", kind="compat", color="#C98A6B",
         what="HEC-RAS 6.6 2D with its Eulerian shallow-water option (SWE-EM), the release before 7.0"),
    dict(key="openswmm6", name="OpenSWMM 6", sub="vs SWMM 5.2.4", kind="compat", color="var(--cat-5)",
         what="OpenSWMM Engine v6 (HydroCouple's SWMM 6, pre-release), compared with SWMM 5.2.4"),
    dict(key="epanet20", name="EPANET 2.0", sub="vs EPANET 2.2", kind="compat", color="var(--cat-2)",
         what="EPANET 2.0, compared with EPANET 2.2"),
]
SOLVER = {s["key"]: s for s in SOLVERS}
PRODUCTION_2D = ["hecras", "hecras-em", "telemac", "anuga", "geoclaw", "lisflood-fv1", "lisflood-dg2", "lisflood-acc"]
NOT_YET = ["TUFLOW", "MIKE 21", "Iber", "BASEMENT", "Delft3D FM"]
NOT_YET_COUPLED = ["TUFLOW", "InfoWorks ICM", "MIKE+", "PCSWMM 2D", "Flood Modeller"]
NOT_YET_DRAINAGE = ["InfoWorks ICM", "MIKE+ (MOUSE)", "PCSWMM", "XPSWMM", "Flood Modeller", "HEC-RAS"]


import measures  # noqa: E402  (per-result measures: site/measures.py)
import difference  # noqa: E402  (percent differences: site/difference.py)
import machine_info  # noqa: E402
from benchmark1d2d import configuration as config_records  # noqa: E402
from benchmark1d2d import evidence as evidence_kinds  # noqa: E402

# How each model was set up (configurations/<key>.json): tier and settings changed from default.
CONFIG: dict[str, dict] = config_records.load()


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def tier_of(key: str) -> str | None:
    return (CONFIG.get(key) or {}).get("tier")


def tier_badge(key: str) -> str:
    t = tier_of(key)
    if not t:
        return ""
    name, what = config_records.TIERS[t]
    return f'<span class="tier tier-{t.lower()}" title="{esc(what)}">{esc(t)} · {esc(name)}</span>'


CASES_OPEN = '<div class="muted small">Tests: '


def config_block(key: str, depth: int = 1) -> str:
    """The model's configuration: tier, who set it, and every setting changed from the engine's default."""
    rec = CONFIG.get(key)
    if not rec:
        return ""
    t = rec["tier"]
    name, what = config_records.TIERS[t]
    rows = "".join(
        f'<tr><td>{esc(ch["setting"])}</td><td>{esc(ch["value"])}</td><td>{esc("" if ch.get("default") is None else ch["default"])}</td>'
        f'<td>{("<b>Required by the case.</b> " if ch.get("required_by_case") else "<b>Selects the method tested.</b> " if ch.get("selects_method") else "")}'
        f'{esc(ch["reason"])}{(" <span class=muted>(" + esc(ch["source"]) + ")</span>") if ch.get("source") else ""}'
        f'{(CASES_OPEN + esc(", ".join(ch["cases"])) + "</div>") if ch.get("cases") else ""}</td></tr>'
        for ch in rec["changed_from_default"])
    table = (f'<div class="table-scroll"><table class="data"><thead><tr><th>Setting</th><th>Value</th><th>Default</th><th>Why</th></tr></thead>'
             f'<tbody>{rows}</tbody></table></div>') if rows else '<p class="small">No setting is listed as changed from the engine\'s default.</p>'
    up = "../" * depth
    src = f'{BLOB}configurations/{esc(key)}.json'
    return (f'<section class="section config" id="setup"><h2>How it was set up</h2>'
            f'<p>{tier_badge(key)} <span class="muted">{esc(what)} Set by: {esc(rec["set_by"])}. '
            f'Engine: {esc(rec["engine"]["name"])} {esc(rec["engine"]["version"])}'
            f'{(" (" + esc(rec["engine"]["pin"]) + ")") if rec["engine"].get("pin") else ""}.</span></p>'
            f'<h3>Settings changed from the engine\'s default</h3>{table}'
            f'<p class="small muted">{esc(config_records.AUDIT[rec["defaults_audit"]])} '
            f'{esc(rec.get("notes", ""))} <a href="{src}">Configuration record</a> · '
            f'<a href="{up}setups.html#propose">Think a better set-up exists? Propose it: the suite re-runs it and shows it beside this one, under your name.</a></p></section>')


def score_pill(card: dict | None) -> str:
    """A result's measure: its largest percent difference from the right answer over the test's accuracy checks."""
    if card is None:
        return '<span class="score sn">Not run</span>'
    sc = measures.score(card)
    return (f'<span class="score {measures.klass(sc)}" title="Largest percent difference from the right answer over the test’s accuracy checks">'
            f'{esc(measures.label(sc))}</span>')


def engine_line(card: dict) -> str:
    """What the engine said about its own run (SWMM's report: unconverged steps, continuity errors)."""
    rep = (card.get("run") or {}).get("engine") or {}
    if not rep:
        return ""
    bits = []
    if rep.get("steps_not_converging_pct") is not None:
        bits.append(f'{nice(rep["steps_not_converging_pct"], 3)} % of routing steps not converging')
    if rep.get("routing_continuity_pct") is not None:
        bits.append(f'flow-routing continuity error {rep["routing_continuity_pct"]:+.2f} %')
    if rep.get("runoff_continuity_pct") is not None:
        bits.append(f'runoff continuity {rep["runoff_continuity_pct"]:+.2f} %')
    if rep.get("engine_report") == "hecras-hdf":  # HEC-RAS's own record of the run (review F11)
        if rep.get("file_version"):
            bits.append(f'written by {rep["file_version"]}')
        if rep.get("solution"):
            bits.append(str(rep["solution"]))
        if rep.get("computation_time_total"):
            bits.append(f'compute time {rep["computation_time_total"]}')
        if rep.get("volume_error_pct") is not None:
            bits.append(f'volume accounting error {rep["volume_error_pct"]:+.3g} %')
        if rep.get("executable_sha256"):
            bits.append(f'{PureWindowsPath(str(rep.get("executable", "Ras.exe"))).name} SHA-256 {rep["executable_sha256"][:12]}…')
    if not bits:
        return ""
    if rep.get("flagged"):
        return (f'<p class="small engine-flag"><b>The engine flags this run.</b> Its own report: {esc("; ".join(bits))} '
                f'(a run is flagged above 10 % unconverged steps or a 10 % continuity or volume error). The numbers are shown as measured.</p>')
    return f'<p class="small muted engine-line">Engine report on the scored run: {esc("; ".join(bits))}.</p>'


def run_line(card: dict) -> str:
    """How long the run took, and on what, and the engine's own report on it."""
    r = card.get("run") or {}
    ad = (card.get("solver") or {}).get("adapter") or ""
    if ad:  # SWMM reads HEAD_TOLERANCE 0 as "use the default"; say so rather than show a bare zero
        ad = re.sub(r"HEAD_TOLERANCE 0(?=[),;]|$)", "HEAD_TOLERANCE 0, which SWMM reads as its default 0.0015 m", ad)
    out = (f'<p class="small muted settings-line"><b>Settings:</b> {esc(ad)}</p>' if ad and ad not in ("generic_parquet",) else "") + engine_line(card)
    if r.get("wall_seconds") is None:
        return out
    return (f'<p class="small run-time">Run time, finest grid: <b>{esc(measures.fmt_time(r["wall_seconds"]))}</b>'
            f' <span class="muted">· {esc(machine_info.summary(r.get("machine")))}</span></p>') + out


def solver_key(name: str) -> str | None:
    n = (name or "").lower()
    if n.startswith("tsnet"):
        return "tsnet"
    if n.startswith("basilisk"):
        return "basilisk"
    if n.startswith("landlab"):
        return "landlab"
    if n.startswith("wntr"):
        return "wntr"
    if n.startswith("demo-swe2d"):
        return "demo2d"
    if n.startswith("demo"):
        return "demo1d"
    if n.startswith("openswmm engine v6 1d/2d"):
        return "openswmm-2d-x" if "four triangles" in n else "openswmm-2d"
    if n.startswith("openswmm engine v6 dynamic wave"):
        return "openswmm-dw-converged" if "converged iteration" in n else "openswmm-dw"
    if n.startswith("openswmm engine v6 finite volume"):
        return "openswmm-fv"
    if n.startswith("openswmm engine"):
        return "openswmm6"
    if n.startswith("epa swmm 5.2.4") and "official" not in n:
        return "swmm524-converged" if "converged iteration" in n else ("swmm524-defaults" if "own iteration defaults" in n else "swmm524")
    if "epanet 2.2" in n:
        return "epanet22"
    if "epanet 2.0" in n:
        return "epanet20"
    if "swmm 5.1" in n:
        return "swmm515"
    if "telemac" in n:
        return "telemac"
    if "hec-ras" in n and "pipe network" in n:
        return "hecras-pipes"
    if "hec-ras" in n:
        if n.startswith("hec-ras 6.6"):
            return "hecras66-em" if "swe-em" in n else "hecras66"
        return "hecras-em" if "swe-em" in n else "hecras"
    if n.startswith("anuga"):
        return "anuga"
    if n.startswith("geoclaw"):
        return "geoclaw"
    if n.startswith("swmm–anuga coupled") or n.startswith("swmm-anuga coupled"):
        return "swmm-anuga"
    if n.startswith("hydra "):
        return "hydra-wds" if "water distribution" in n else "hydra-uds"
    if n.startswith("hydronet"):
        return "hydronet-pinn" if "pinn" in n else "hydronet-fvm"
    if n.startswith("lisflood"):
        for k in ("fv1", "dg2", "acc"):
            if k in n:
                return f"lisflood-{k}"
    return None


SUBMITTED_COLORS = ["#8C564B", "#17807E", "#B8860B", "#5D6D7E", "#A23B72", "#3B7A57"]


def register_submitted(solver: dict) -> str:
    """A column for results a solver's developer or user ran and submitted."""
    import re as _re

    key = "sub-" + _re.sub(r"[^a-z0-9]+", "-", f"{solver['name']}".lower()).strip("-")
    if key not in SOLVER:
        n = sum(1 for s in SOLVERS if s["kind"] == "submitted")
        owner = solver.get("run_by") == "owner"
        entry = dict(key=key, name=solver["name"], sub=f"{'run by' if owner else 'submitted by'} {solver['submitted_by']}", kind="submitted",
                     color=SUBMITTED_COLORS[n % len(SUBMITTED_COLORS)],
                     what=(f"{solver['name']}, run on {solver['submitted_by']}'s own machine through the suite's workflow, "
                           "and scored by the suite with the same scorer as every other run" if owner else
                           f"{solver['name']}, run by {solver['submitted_by']} and submitted as results files; "
                           "scored by the suite with the same scorer as every other run"))
        SOLVERS.append(entry)
        SOLVER[key] = entry
        CONFIG[key] = config_records.for_submission(
            {"solver": solver, "submitted_by": solver.get("submitted_by"), "tier": solver.get("tier"),
             "changed_from_default": solver.get("changed_from_default")}, key)
    return key


def register_setup(solver: dict) -> str | None:
    """A column for a set-up someone proposed for one of the suite's models, re-run by the suite (benchmark1d2d.setups)."""
    import re as _re

    st = solver["setup"]
    if st["slug"].startswith("_"):
        return None  # worked examples run in CI but are not shown
    base_key = solver_key(_re.sub(r" · set-up “.*”$", "", solver["name"]))
    base = SOLVER.get(base_key or "")
    key = "setup-" + _re.sub(r"[^a-z0-9]+", "-", st["slug"].lower()).strip("-")
    if key not in SOLVER:
        who = st["proposed_by"]
        entry = dict(key=key, name=base["name"] if base else solver["name"],
                     sub=(f"{base['sub']} · " if base else "") + f"set-up “{st['title']}”", kind="setup", base=base_key,
                     color=(base or {}).get("color", "#5D6D7E"),
                     what=(f"{base['name'] if base else solver['name']} {base['sub'] if base else ''}, with the set-up “{st['title']}” proposed by {who}"
                           + (" following the developer's published guidance" if st.get("tier") == "T1" else "")
                           + "; the suite applied the settings to its own model files and re-ran it"))
        SOLVERS.append(entry)
        SOLVER[key] = entry
        brec = CONFIG.get(base_key or "", {})
        CONFIG[key] = {
            "schema_version": "1.0.0", "key": key, "engine": brec.get("engine", {"name": solver["name"], "version": solver.get("version", "")}),
            "tier": st.get("tier", "T2"), "set_by": who + (f" (GitHub {st['github_user']})" if st.get("github_user") else ""),
            "changed_from_default": [
                {"setting": c["setting"], "value": c["value"], "default": c.get("was"),
                 "reason": f"Proposed set-up “{st['title']}”" + (f"; the suite's own set-up uses {c['was']}" if c.get("was") else ""),
                 **({"source": st["guidance_source"]} if st.get("guidance_source") else {})}
                for c in st["changes"]] + [ch for ch in brec.get("changed_from_default", []) if ch["setting"] not in {c["setting"] for c in st["changes"]}],
            "defaults_audit": brec.get("defaults_audit", "pending"),
            "notes": f"Proposed in setups/{st['slug']}/setup.json; the suite re-runs it with the same runner as {base_key}.",
        }
    return key


def load_runs(dirs: list[Path]) -> dict[str, dict[str, dict]]:
    """test_id -> solver key -> score card (later directories win)."""
    runs: dict[str, dict[str, dict]] = {}
    for d in dirs:
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*.scorecard.json")):
            if "cross_build" in p.parts:
                continue
            try:
                c = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if (c.get("solver") or {}).get("setup"):
                k = register_setup(c["solver"])  # checked first: its name starts with the base model's
            elif (c.get("solver") or {}).get("submitted_by"):
                if any(part.startswith("_") for part in p.parts[-3:]):
                    continue  # worked examples are scored in CI, not shown
                k = register_submitted(c["solver"])
            else:
                k = solver_key((c.get("solver") or {}).get("name", ""))
            if k is None or "test_id" not in c:
                continue
            c["_path"] = p
            method_v2.apply(c)
            runs.setdefault(c["test_id"], {})[k] = c
    return runs


def sid_of(test_id: str) -> str:
    return test_id.split("_")[0]


def story(m: dict) -> dict:
    s = dict(STORIES.get(sid_of(m["test_id"]), {}))
    s.setdefault("name", m.get("title", m["test_id"]))
    s.setdefault("group", "compat" if m["track"] == "B" else "rivers")
    s.setdefault("question", m.get("description", ""))
    s.setdefault("what", m.get("description", ""))
    s.setdefault("why", "")
    s.setdefault("must", [])
    return s


# ── plain-language numbers ──────────────────────────────────────────────────


def nice(v: float, sig: int = 2) -> str:
    if v is None or not math.isfinite(v):
        return "n/a"
    a = abs(v)
    if a == 0:
        return "0"
    if a < 1e-4:
        return "< 0.0001"
    if a >= 100:
        return f"{v:,.0f}"
    digits = max(sig - 1 - int(math.floor(math.log10(a))), 0)
    s = f"{v:.{digits}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def length(v: float) -> str:
    a = abs(v)
    if a < 0.01:
        return f"{nice(v * 1000)} mm"
    if a < 1:
        return f"{nice(v * 100)} cm"
    return f"{nice(v, 3)} m"


def with_units(v: float, units: str) -> str:
    u = (units or "").strip()
    if u == "m":
        return length(v)
    if u == "%":
        return f"{nice(v)} %"
    if u in ("1", ""):
        return nice(v)
    return f"{nice(v, 3)} {u}"


CHECK_LABELS = {
    "jump_profile": "Depth profile",
    "jump_stays_put": "Jump stays put",
    "final_level_p1": "Pond level, point 1",
    "final_level_p2": "Pond level, point 2",
    "peak_level": "Peak level",
    "final_volume": "Water stored",
    "mass_conservation": "Water conserved",
    "head_profile": "Heads along the pipe",
    "head_loss": "Head loss",
    "nodal_head": "Junction heads",
    "link_flow": "Pipe flows",
    "peak_pressure": "Peak pressure",
    "storage_balance": "Water stored by compression",
    "concentration_L1": "Concentration profile",
    "peak_depth": "Peak depths",
    "volume": "Volumes",
    "link_volume": "Volumes",
    "peak_timing": "Timing",
}


STATE_LABELS = {
    "exchange_flow": "Manhole outflow", "street_depth": "Street depth", "final_level": "Final level",
    "discharged_volume": "Water discharged", "surface_empty": "Left on the surface", "final_level_p1": "Final level at P1",
    "final_level_p2": "Final level at P2", "peak_level": "Peak level", "final_volume": "Water stored at the end",
}


def check_label(c: dict) -> str:
    if c["id"] in CHECK_LABELS:
        return CHECK_LABELS[c["id"]]
    metric, var = c["metric"], c.get("variable", "h")
    if metric == "global_mass_error":
        return "Tracer conserved" if var == "c" else "Water conserved"
    if metric in ("L1", "L2", "Linf"):
        word = {"L1": "Average", "L2": "Typical", "Linf": "Worst"}[metric]
        return f"{word} {VAR_WORDS.get(var, var)} error"
    if metric == "expected_state_error":
        return STATE_LABELS.get(c["id"], c["id"].replace("_", " ").capitalize())
    return CHECK_NAMES.get(metric, c["id"].replace("_", " ").capitalize())


def check_value(c: dict, observed: float | None) -> str:
    if observed is None:
        return "not computed"
    units = c["threshold"].get("units", "")
    metric = c["metric"]
    if metric == "front_position_error":
        return f"{with_units(abs(observed), units)} from exact"
    if metric == "volume_front_error":
        return f"{with_units(abs(observed), units)} {'behind' if observed < 0 else 'ahead of'} exact"
    if metric in ("global_mass_error", "storage_balance_error"):
        return f"{with_units(abs(observed), units)} error"
    if metric in ("L1", "L2", "Linf"):
        return f"{with_units(abs(observed), units)} off"
    if metric == "NSE":
        return f"NSE {nice(observed, 3)}"
    return f"{with_units(abs(observed), units)} off"


def check_limit(c: dict) -> str:
    thr = c["threshold"]
    op = thr["op"]
    v = with_units(float(thr["value"]), thr.get("units", ""))
    return {"abs<=": f"allowed: {v}", "<=": f"allowed: {v}", ">=": f"needed: at least {v}"}.get(op, f"{op} {v}")


def plain_note(text: str) -> str:
    """A finding as written (the notes are measurements; scoring method 3.0 has no verdicts)."""
    return text or ""


def _margin_span(ck: dict) -> str:
    t = review.margin_text(ck.get("margin"))
    if ck.get("state") == "info":
        t = t.replace("the limit", "the guide")
    return f' · <span class="mg">{esc(t)}</span>' if t else ""


# Sensitivity envelopes (scripts/sensitivity_swmm.py, scripts/sensitivity.py): model key -> its file, loaded once.
SENSITIVITY: dict[str, dict] = {}
for _p in sorted(p for p in (Path(__file__).parent / "fixtures" / "sensitivity").glob("*.json") if not p.name.endswith(".partial.json")):
    try:
        _d = json.loads(_p.read_text(encoding="utf-8"))
        SENSITIVITY[_d["model"]] = _d
    except (OSError, ValueError, KeyError):
        pass


def sensitivity_html(sid: str) -> str:
    """How far reasonable set-up choices move each audited model's result on this test (protocol 4.0 §3): one compact table."""
    rows, dates = [], []
    for key, d in SENSITIVITY.items():
        e = (d.get("tests") or {}).get(sid)
        if not e or key not in SOLVER:
            continue
        sub = "".join(
            f'<tr><td>{esc(d["variants"].get(v, v))}</td><td class="num">'
            + (f'<span class="lb-cell {measures.klass(r.get("percent_difference"))}">{esc(measures.short(r.get("percent_difference")))}</span>' if r.get("completed") else "did not run")
            + f'</td><td class="small">{"engine flags the run" if r.get("engine_flagged") else ""}</td></tr>'
            for v, r in e["variants"].items())
        big = (e["high"] or 0) > 2 * max(e["low"] or 0, 0.5)
        lo_v = d["variants"].get(e["low_variant"], e["low_variant"])
        hi_v = d["variants"].get(e["high_variant"], e["high_variant"])
        rows.append(
            f'<tr><td><b>{esc(SOLVER[key]["name"])}</b><div class="small muted">{esc(SOLVER[key].get("sub", ""))}</div></td><td class="num">{len(e["variants"])}</td>'
            f'<td><b>{esc(measures.short(e["low"]))}</b> to <b>{esc(measures.short(e["high"]))}</b>'
            f'<div class="small muted">{esc(lo_v)} / {esc(hi_v)}</div></td>'
            f'<td>{"<b>As much as the software</b>" if big else "Little"}</td>'
            f'<td><details><summary>Every set-up</summary><div class="table-scroll"><table class="tb"><tbody>{sub}</tbody></table></div></details></td></tr>')
        dates.append(f'{esc(d.get("date", ""))}{(" with " + esc(d["engine"])) if d.get("engine") else ""} by <a href="{BLOB}{esc(d.get("script", ""))}">{esc(d.get("script", ""))}</a>')
    if not rows:
        return ""
    return (f'<div class="sens"><h3>How much the set-up matters</h3>'
            f'<p class="small">Each audited model was re-run with set-ups a competent user could choose, one option changed at a time from the published one. '
            f'Geometry, boundaries, friction and grid stay the test\'s own.</p>'
            f'<div class="table-scroll"><table class="tb sens-tb"><thead><tr><th>Model</th><th class="num">Set-ups</th><th>Result ranges from (best / worst set-up)</th>'
            f'<th>Set-up moves it</th><th></th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
            f'<p class="small muted">Run {"; ".join(dict.fromkeys(dates))}. Think a set-up outside these ranges would do better? '
            f'<a href="../setups.html#propose">Propose it</a>.</p></div>')


ROLE_WORDS = {"calibration": "calibration: a team may tune against it", "scored": "scored: nobody may tune against it",
              "held_back": "held back: released only when a round closes"}


def data_card_html(m: dict) -> str:
    """A validation case's data card and declared design (evidence protocol 4.0)."""
    dc = m.get("data_card")
    if not dc:
        return ""
    issues = "".join(f"<li>{esc(i)}</li>" for i in dc.get("known_issues") or [])
    vd = m.get("validation_design") or {}
    design = ""
    if vd:
        mode = {"engine": "Engine validation: a fixed, published model is run unchanged. It isolates the engine but mostly measures the model.",
                "practice": "Practice validation: each team builds its own model from the raw data. It tests the code, the modeller and the workflow together."}[vd["mode"]]
        evs = "".join(f'<li><b>{esc(e["id"])}</b> — {esc(ROLE_WORDS[e["role"]])}{(". " + esc(e["notes"])) if e.get("notes") else ""}</li>' for e in vd["events"])
        design = (f'<div class="card"><h2>How it is scored</h2><p>{esc(mode)}</p><ul>{evs}</ul>'
                  f'{("<p class=small>" + esc(vd["holdout_policy"]) + "</p>") if vd.get("holdout_policy") else ""}'
                  f'<p class="small muted">Declared {esc(vd["declared"])}, before any run; it does not change once results are published.</p></div>')
    return (f'<section class="story grid"><div class="card"><h2>The observations</h2>'
            f'<p><b>What was measured.</b> {esc(dc["measured"])}</p><p><b>How.</b> {esc(dc["method"])}</p>'
            f'<p><b>Their own uncertainty.</b> {esc(dc["uncertainty"])}</p>'
            f'{("<p><b>Known issues.</b></p><ul>" + issues + "</ul>") if issues else ""}</div>'
            f'<div class="card"><h2>What it can and cannot show</h2><p><b>A model must get right:</b> {esc(dc["exercises"])}</p>'
            f'<p><b>What a match or a miss does not show:</b> {esc(dc["cannot_tell"])}</p></div>{design}</section>')


def significance_note(d: dict, observed) -> str:
    """'within / beyond the engineering-significance value (source)' when the check carries one (protocol 4.0)."""
    sg = d.get("significance")
    if not sg or not isinstance(observed, (int, float)) or observed != observed:
        return ""
    within = observed >= sg["value"] if sg.get("op") == ">=" else abs(observed) <= sg["value"]
    shown = f'{"≥ " if sg.get("op") == ">=" else "±"}{nice(sg["value"], 3)}{"" if sg["units"] == "1" else " " + sg["units"]}'
    return f'{"meets" if within else "misses"} the practice value {shown} ({sg["source"].split(";")[0].split(",")[0]})'


def checks_for(m: dict, card: dict) -> list[dict]:
    """Every check of one run in plain words: label, measured value, and that value as a percent difference."""
    defs = {c["id"]: c for c in m["scoring"]["criteria"]}
    tid = card.get("test_id", m["test_id"])
    out = []
    for r in card.get("criteria_results", []):
        d = defs.get(r["id"], r)
        d = {**d, "threshold": r.get("threshold", d.get("threshold", {}))}
        gating = bool(r.get("gating", True))
        pct = difference.percent(tid, {**r, "threshold": d["threshold"], "metric": d.get("metric", r.get("metric"))})
        of = difference.of_what(tid, {**r, "threshold": d["threshold"], "metric": d.get("metric", r.get("metric"))})
        already_pct = (d["threshold"].get("units") or "").strip() == "%" and d["threshold"].get("op") != ">="
        k = difference.kind({**r, "metric": d.get("metric", r.get("metric")), "threshold": d["threshold"]})
        scored = gating and k == "accuracy" or (gating and r is (difference.worst_check(card) or {}))
        if k == "accuracy":
            diff = "" if already_pct else (f"{measures.short(pct)} {of}".strip() if pct is not None else "")
        elif k == "skill":
            diff = "skill score (1 is perfect)" + (f" · scored as {measures.short(pct)} {of}" if scored and pct is not None else "")
        elif k == "conservation":
            diff = "conservation, reported beside the score" if not scored else ""
        else:
            diff = "timing, reported beside the score, in seconds"
        sig = significance_note(d, r.get("observed"))
        if sig:
            diff = f"{diff} · {sig}" if diff else sig
        out.append(dict(label=check_label(d), value=check_value(d, r.get("observed")),
                        limit=diff if gating else ("reported, not counted" + (f" · {diff}" if diff else "")),
                        pct=pct if scored else None, state="m" if scored else "info", gating=gating, kind=k))
    conv = card.get("convergence_result") or {}
    if conv.get("errors"):
        cv = (card.get("_judged") or method_v2.assess(card))["converges"]
        p, ci = cv.get("order"), cv.get("ci")
        value = (f"rate {p:.2f}" + (f" (90 % range {ci[0]:.2f} to {ci[1]:.2f})" if ci else "")).replace("-", "−") if p is not None else "no rate"
        expect = (m.get("scoring") or {}).get("convergence", {}).get("expected_order")
        need = (card.get("convergence_result") or {}).get("min_observed_order")
        note = ((f"the scheme's design order is {nice(expect, 1)}" if expect else "how fast the error shrinks")
                + (f"; below {nice(need, 2)} the error is not shrinking as it should" if need else ""))
        if cv.get("verdict") == "at_floor":
            note = "already at the solver's own precision"
        sp, er = conv.get("spacings") or [], conv.get("errors") or []
        if len(sp) == len(er) and sp:
            sdx = (card.get("run") or {}).get("scored_dx", min(sp))
            per = " · ".join(f"{nice(x, 3)} m: {nice(e, 3)}" for x, e in sorted(zip(sp, er), reverse=True))
            out.append(dict(label=f"Error by grid ({conv.get('norm', '')} {conv.get('variable', '')})".replace(" )", ")"), value=per,
                            limit=f"reported, not counted · the checks above are scored on the {nice(sdx, 3)} m grid", pct=None, state="info", gating=False, kind="grid"))
        out.append(dict(label="Improves with finer grids", value=value, limit=f"reported, not counted · {note}", pct=None, state="info", gating=False))
    return out


def summary_line(m: dict, card: dict) -> str:
    """One plain sentence for the results panel."""
    parts = []
    for c in checks_for(m, card):
        parts.append(f"{c['label']}: {c['value']} ({c['limit']})")
    return ". ".join(parts) + "."


# Findings worth a sentence on a model card: (short id, solver key) -> text
NOTES = {
    ("A1F-010", "telemac"): "The front is 5.8 m behind the exact one and depths are within 1.4 mm on average. The error shrinks on finer grids at a rate of 0.69 (90 % range 0.64 to 0.73), below the scheme's design order of 1. The thin leading edge, 1 mm deep, lags further (39 m): it stays dry too long. HLLC and second-order settings did not change that.",
    ("A1F-001", "hecras66"): "HEC-RAS stores input elevations to the nearest 0.001 ft (0.3 mm), even in a metric project. The depth error therefore stops at about 0.1 mm on every grid and cannot shrink with the grid, so its convergence rate says nothing about the scheme.",
    ("A1F-010", "hecras66"): "The flood advances as a steep bore and its front is 97 m behind the exact one; the error does not fall on finer grids. HEC-RAS 2D was built and run with no GUI step; the dam-break step was carried in by a restart file.",
    ("A1F-010", "hecras66-em"): "SWE-EM, the option HEC recommends for dam breaks, gets 40 m closer than the default SWE-ELM (58 m behind) but does not converge.",
    ("A1F-011", "hecras66"): "The bore is in about the right place (depth error 5 mm), but the error does not fall on finer grids.",
    ("A1F-011", "hecras66-em"): "Error 8 mm, but it grows slightly on finer grids.",
    ("A1F-010", "swmm524"): "SWMM's dynamic-wave routing is built for sewer networks, not dam breaks: the front is 41 m behind and the error does not shrink on finer grids. One conduit near x = 1,126 m also spikes to a 9 m depth at the reporting time (the chart clips it); that is the engine's own output, not a plotting fault.",
    ("A1F-011", "swmm524"): "The bore smears and lags, and the stored water drifts 4 % above the exact volume: dynamic-wave routing is not built for moving shocks.",
    ("A1F-010", "openswmm-dw"): "Identical, number for number, to EPA SWMM 5.2.4: OpenSWMM 6 keeps the original dynamic-wave solver, including the 9 m one-conduit spike near x = 1,126 m.",
    ("A1F-011", "openswmm-dw"): "Identical, number for number, to EPA SWMM 5.2.4: OpenSWMM 6 keeps the original dynamic-wave solver.",
    ("A1F-001", "openswmm-dw"): "Identical, number for number, to EPA SWMM 5.2.4.",
    ("A1F-011", "openswmm-fv"): "OpenSWMM 6's new finite-volume routing is 1 mm from the exact answer where SWMM's dynamic wave is 37 mm off. Its convergence rate is 0.87 (90 % range 0.79 to 0.95), close to the design order of 1.",
    ("A1F-010", "openswmm-fv"): "3.3 m behind the exact front, where dynamic wave is 41 m behind, and it conserves water. The error shrinks at a rate of 0.66 (90 % range 0.54 to 0.77), below the design order of 1.",
    ("A1F-001", "openswmm-fv"): "0.4 mm off. Its convergence rate fitted through the four grids is 0.79 (90 % range 0.73 to 0.85); dynamic wave reaches 1.8.",
    ("B-RTC-001", "openswmm6"): "Pumps switch the same 74 times, but one node peaks 50 % higher than in SWMM 5.2.4, at a different time; worth a look by the OpenSWMM developers.",
    ("A1F-010", "lisflood-acc"): "The local-inertia scheme leaves out the advection term, so it is not expected to get a dam break right; it is shown because it is what most LISFLOOD-FP users run.",
    ("A1F-011", "lisflood-acc"): "The local-inertia scheme leaves out the advection term, so it cannot form the right bore; it is shown because it is what most LISFLOOD-FP users run.",
    ("A2C-EA1", "lisflood-acc"): "The pond settles 5 mm above the sill. The stored volume is 2.7 % above the figure integrated on the EA's 2 m DEM; that check does not gate, because a 10 m grid samples the ground differently.",
    ("A2C-EA4", "lisflood-fv1"): "Run at the specification's 5 m grid (the demo solver uses the allowed 10 m alternative). The inflow enters as LISFLOOD-FP point sources on the cells the inflow line crosses.",
    ("A2A-020", "telemac"): "Run with TELEMAC's HLLC scheme: its default kinetic scheme goes unstable with this supercritical inflow. The depth is right (1 cm) and converges, but the stored water is 0.15 % above exact, as with ANUGA (0.13 % below).",
    ("A2A-010", "telemac"): "0.13 mm from the exact water level, converging at first order. The inflow discharge and outlet level are listed in the order TELEMAC numbers its open boundaries.",
    ("A2C-EA2", "telemac"): "Run with a 1 s largest step, as for the other codes: with TELEMAC's step left to the 5-minute output interval, the dry start took long first steps that undersampled the inflow and lost 6 % of the water.",
    ("A2A-010", "hecras66"): "Very accurate (0.09 mm), but the error stops falling below about 0.1 mm on finer grids (0.54, 0.16, 0.12, 0.09 mm), so its convergence rate's range is wide (0.11 to 1.50). HEC-RAS stops iterating at its default water-surface tolerance (0.01), which is the likely floor.",
    ("A2A-010", "hecras66-em"): "As SWE-ELM: 0.06 mm, but the error levels off near 0.1 mm on finer grids (rate 1.02, 90 % range 0.43 to 1.60).",
    ("A2C-EA1", "hecras66"): "Run on the EA's own 2 m DEM, which HEC-RAS uses as sub-grid terrain. The pond settles 1.3 cm above the sill.",
    ("A2C-EA2", "hecras66"): "HEC-RAS's own volume accounting reports 1.4 % more water stored than flowed in (98,576 m³ from 97,194 m³). Integrating its water levels over the 2 m DEM gives +0.76 %. Run on the EA's own 2 m DEM as sub-grid terrain.",
    ("A2C-EA2", "hecras66-em"): "As SWE-ELM: HEC-RAS's own accounting shows a 1.4 % volume error.",
    ("A1F-010", "hydronet-fvm"): "The dam never breaks: no water crosses onto the dry bed. HydroNet's Roe residual uses a fixed 1 cm dry threshold and, at a face between a wet and a dry cell, the wet cell's own flux, so still water next to dry ground feels no net force. The same happens below a 1 cm downstream layer. Mass is conserved because nothing moves.",
    ("A1F-011", "hydronet-fvm"): "Into 10 cm of water the dam break runs normally: depth error 1.4 mm and mass 0.016 %, but the error falls at a rate of 0.70 (90 % range 0.68 to 0.72; minimum 0.8).",
    ("A1F-011", "hydronet-pinn"): "The trained network smears the bore and the rarefaction: average depth error 12.6 cm, 4.5 % of the water lost, and no improvement on finer grids. Trained with the recipe of HydroNet's own dam-break example, which on its own 20 m, 1 s case gives an RMS error of 6 cm on a 2 m dam (3 %); this case is 2 km over 30 s.",
    ("A1D-001", "openswmm-fv"): "Accurate mid-line (under 2 mm), but up to 1.4 cm too deep in the pipes next to the normal-depth outfalls and 7 mm too deep in the first pipes below the inflows. EPA SWMM 5.2.4 holds normal depth to 0.3 mm everywhere.",
    ("A1D-002", "openswmm-fv"): "The pipes are surcharged and the finite-volume routing overestimates the friction loss: the hydraulic grade line falls 1.42 m over the five pipes instead of 1.19 m (19 % more), so the upstream manholes stand up to 28 cm too high. Dynamic wave in the same engine is 0.4 mm from exact.",
    ("A1D-001", "hydra-uds"): "Exact to rounding (0.0005 mm): Hydra computes the circular section exactly, where the SWMM engines interpolate a 51-entry table (0.27 mm off).",
    ("A1D-005", "openswmm-fv"): "3.7 mm. With one cell per pipe (FV_MIN_CELLS 1, as on the channel tests) it is 2.2 cm off; the default subdivides each pipe.",
    ("A1F-041", "anuga"): "Within 0.7 mm with the SWASHES downstream condition (0.66 m held while the outflow is subcritical); three grids leave its convergence rate's range wide (0.69 to 1.14). With a free (transmissive) outflow instead, ANUGA settled on a fully subcritical state 1.06 m deep, 0.39 m off.",
    ("A1F-043", "anuga"): "Nothing moves (velocities 1e-14 m/s). The worst depth difference, 1.7 mm, is in the cells cut by the shoreline, where a cell-mean depth on the sloping bump differs from the exact depth at the cell centre; that check is informational.",
    ("A12-010", "swmm-anuga"): "The street carries exactly what the manhole releases (0.5 m³/s, depth 0.1 mm from exact), but 5 m³ of the 885 m³ is missing at the end (0.56 %). The coupler moves water exactly; the loss is SWMM's own continuity error (0.50 % in its report), made as the dead-end pipe filled and surcharged.",
    ("A12-011", "swmm-anuga"): "While the pipe runs full, SWMM's reported pipe and manhole volumes exceed its own balance by up to 3.1 m³ (1.2 %), which disappears as the pipe empties: its end-of-run continuity error is 0.000 %.",
    ("A12-012", "swmm-anuga"): "180.05 m³ out of 180 m³ in. As in A12-011, SWMM's reported storage is off by up to 2.4 m³ while surcharged, and back to balance once the pipes drain.",
    ("A12-010", "openswmm-2d"): "With OpenSWMM's own coupling and defaults: the manhole passes 0.503 m³/s onto the street (0.5 exact), the street runs 0.6 mm from normal depth, and the water balances to 0.01 m³ of 900 m³.",
    ("A12-010", "openswmm-2d-x"): "Same exchange and balance as on the two-triangle mesh, but with each square cut into four triangles the street runs 85.7 mm deep instead of 77.7 mm. The same model on the simpler two-triangle mesh is 0.6 mm off: the sheet flow depends on how the grid is triangulated.",
    ("A12-011", "openswmm-2d"): "The yard drains 12 mm below the 5 cm gully crest, so 4 % too much leaves by the outfall. OpenSWMM's exchange is meant to close at the crest, and a still pond 1 cm below it does not drain, but here it kept draining at 0.035–0.045 m³/s for about ten minutes while both the surface and the manhole head were below the crest. The 1.5 m³ missing from the balance is the network's own continuity error (0.62 % in its report).",
    ("A12-011", "openswmm-2d-x"): "As on the two-triangle mesh: the yard drains 14 mm below the crest and 5 % too much leaves by the outfall; the exchange keeps running below the crest while the yard drains. The balance closes (0.31 % short, the network's own continuity error).",
    ("A12-012", "openswmm-2d"): "110 m³ surges onto the surface and drains back; 179.6 of the 180 m³ leaves by the outfall and 0.4 m³ stays on the slope. The balance closes to 0.03 m³.",
    ("A12-012", "openswmm-2d-x"): "As on the two-triangle mesh: 179.6 m³ out, 0.4 m³ left on the slope, balance within 0.03 m³.",
    ("A12-010", "hecras-pipes"): "The manhole passes exactly 0.5 m³/s onto the street, but the street runs 83.6 mm deep where normal depth is 77.7 mm. The suite's balance (2D cells, the pipe cells' volume tables, the outflow line) is 4.3 m³ short of 900 m³ (0.48 %); HEC-RAS's own report closes to 0.017 %.",
    ("A12-011", "hecras-pipes"): "The yard drains to 58 mm, 8 mm above the 5 cm gully crest, and 221.3 of the 225 m³ leaves by the outfall (1.6 % short). The balance gains 3.7 m³ (1.4 %); HEC-RAS's own report shows 0.88 %.",
    ("A12-012", "hecras-pipes"): "The surge goes onto the slope and drains back: 182.3 m³ leaves by the outfall for 180 m³ in, 0.7 m³ stays on the surface. The balance gains 2.5 m³ (1.4 %); HEC-RAS's own report shows 1.9 %. The pipe network runs on its own Courant-controlled step: on the 2D step alone (up to 8.6 s) its solution went unstable after 15 minutes.",
    ("A1F-010", "hydronet-pinn"): "The trained network spreads 0.3–0.4 m of water over the whole dry channel downstream, so its front is 713 m ahead of the exact one; it gains 3.3 % of the water, and the error grows on finer grids. Its own finite-volume engine, by contrast, never starts the flow.",
}
CASE_NOTES = {
    "A1F-100": "This is a validation of the published Bellinge model against its gauges, not a comparison of engines: the SWMM-family engines run the same model file and land within each other's build noise (two builds of EPA SWMM 5.2.4 from the same source differ by more than 5 cm in peak depth at 75 of the model's 1,020 nodes, as Bob Dickinson measured with his Bellinge Explorer, 17 October 2026).",
    "A1F-040": "The SWMM dynamic-wave engines (EPA SWMM 5.2.4, OpenSWMM v6 dynamic wave and Hydra) never settle on this frictionless channel with 10 and 5 cm conduits, even with a 0.0025 s routing step: depths swing by more than a metre. On 20 cm conduits SWMM 5.2.4 is within 8 mm on the subcritical case. OpenSWMM v6's finite-volume routing stays close on all four bump tests.",
    "A1F-041": "The SWMM dynamic-wave engines (EPA SWMM 5.2.4, OpenSWMM v6 dynamic wave and Hydra) never settle on this frictionless channel with 10 and 5 cm conduits, even with a 0.0025 s routing step: depths swing by more than a metre. On 20 cm conduits SWMM 5.2.4 is within 8 mm on the subcritical case. OpenSWMM v6's finite-volume routing stays close on all four bump tests.",
    "A1F-042": "The SWMM dynamic-wave engines (EPA SWMM 5.2.4, OpenSWMM v6 dynamic wave and Hydra) never settle on this frictionless channel with 10 and 5 cm conduits, even with a 0.0025 s routing step: depths swing by more than a metre. On 20 cm conduits SWMM 5.2.4 is within 8 mm on the subcritical case. OpenSWMM v6's finite-volume routing stays close on all four bump tests.",
    "A1F-043": "Every code that ran keeps the lake still except Hydra (currents up to 0.12 m/s). The SWMM engines needed a routing step matched to the grid: SWMM's variable step follows the flow velocity, so in still water it stays at the routing step, and with a 1 s step on 20 cm conduits a lake on a 0.4 % slope starts sloshing at 1.3 m/s.",
    "A1F-010": "Since version 2 the front is measured by volume: the point beyond which the last 5 % of the released water lies. Version 1 used the 1 mm depth contour, which every production code missed by 12 to 211 m: on the thin tip a millimetre of depth moves that contour about 10 m, and production codes treat water shallower than about 1 mm as dry. The 1 mm edge is still reported, but no longer decides the result.",
}


# ── layout ──────────────────────────────────────────────────────────────────

NAV = [("profiles.html", "Evidence"), ("results.html", "Tests &amp; results"), ("score.html", "Score your model"), ("how-it-works.html", "How it works"), ("about.html", "About")]
FOOT = [("about.html", "About and how to cite"), ("setups.html", "Proposed set-ups"), ("news.html", "What's new"), ("profiles.html", "Evidence profiles"), ("solvers.html", "Models"), ("compare.html", "Side by side"), ("corpus.html", "SWMM corpus"), ("reports.html", "Reports and audit"), ("downloads.html", "Downloads"),
        ("method.html", "Method"), ("get-started.html", "Command line")]
LOGO = ('<svg viewBox="0 0 34 22" aria-hidden="true"><path class="w" d="M1 8 C7 2 11 14 17 8 S27 2 33 8" fill="none" stroke-width="3" stroke-linecap="round"/>'
        '<path class="b" d="M1 18 H33" stroke-width="3" stroke-linecap="round"/></svg>')


def layout(title: str, body: str, active: str, depth: int = 0, description: str = "", scripts: str = "", math: bool = False,
           og_image: str = "assets/og/home.png", path: str = "") -> str:
    up = "../" * depth
    current = ' aria-current="page"'
    nav = "".join(f'<a href="{up}{href}"{current if href == active else ""}>{label}</a>' for href, label in NAV)
    foot = "".join(f'<a href="{up}{href}">{label}</a>' for href, label in FOOT)
    built = datetime.now(timezone.utc).strftime("%d %b %Y")
    full_title = SITE_NAME if title == SITE_NAME else f"{title} · {SITE_NAME}"
    katex = ""
    if math:
        katex = ('<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">'
                 '<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>'
                 '<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description or 'Open benchmarks for flood, river, drainage and water-network models. Every test has a known right answer.')}">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(description or 'Open benchmarks for flood, river, drainage and water-network models. Every test has a known right answer.')}">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE_URL}{esc(path or active)}">
<meta property="og:image" content="{SITE_URL}{esc(og_image)}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="alternate" type="application/atom+xml" title="{SITE_NAME}: what's new" href="{up}feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{up}static/style.css">
<link rel="icon" href="{up}static/favicon.svg" type="image/svg+xml">
<meta name="color-scheme" content="light dark">
<script>try{{var t=localStorage.getItem("theme");if(t==="light"||t==="dark")document.documentElement.setAttribute("data-theme",t)}}catch(e){{}}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-head">
  <div class="wrap">
    <a class="brand" href="{up}index.html">{LOGO}{SITE_NAME}</a>
    <div class="head-tools">
      <button class="theme-toggle" type="button" aria-label="Switch to dark mode" title="Switch to dark mode">{THEME_ICONS}</button>
      <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav">Menu</button>
    </div>
    <nav class="site-nav" id="site-nav" aria-label="Main">{nav}<a class="gh" href="{REPO_URL}">GitHub</a></nav>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="site-foot">
  <div class="wrap">
    <span>{SITE_NAME} · open source (Apache-2.0) · data under each test's own <a href="{BLOB}DATA_LICENSES.md">licence</a> · <a href="{BLOB}{difference.PROTOCOL_DOC}">Evidence protocol {difference.PROTOCOL_VERSION}</a> ({difference.PROTOCOL_DATE}), measured with scorer {difference.METHOD_VERSION} · built {built}</span>
    <nav aria-label="More">{foot}<a href="{REPO_URL}">Source on GitHub</a></nav>
  </div>
</footer>
<script src="{up}static/site.js" defer></script>
{scripts}
{katex}
</body>
</html>
"""


VERDICT_BADGE = {"pass": '<span class="badge pass">✓ Passes</span>', "fail": '<span class="badge fail">✗ Fails</span>',
                 "inconclusive": '<span class="badge unsure">? Inconclusive</span>'}
VERDICT_WORD = {"pass": "passes", "fail": "fails", "inconclusive": "inconclusive"}
SYM = {"m": "", "info": "", "ok": "", "no": "", "unsure": ""}  # measurements, not verdicts: no ✓ or ✗


def two_verdicts(card: dict) -> str:
    """Method 2's two verdicts, when the test has a grid study (otherwise accuracy is the verdict)."""
    a = card.get("_judged") or method_v2.assess(card)
    cv = a["converges"]["verdict"]
    if cv == "n/a":
        return ""
    order = (a["converges"] or {}).get("order")
    need = (card.get("convergence_result") or {}).get("min_observed_order")
    if cv == "at_floor":
        txt = "the error is already at the solver's own precision on every grid"
    elif order is None:
        txt = "not measurable from these grids"
    else:
        ci = (a["converges"] or {}).get("ci")
        txt = (f"<b>{nice(order, 2)}</b>" + (f" (90 % range {nice(ci[0], 2)} to {nice(ci[1], 2)})" if ci else "")
               + (f"; the method's expected rate is {nice(need, 2)} or more" if need else ""))
    return f'<p class="two-verdicts small"><span>Rate the error shrinks on finer grids: {txt}</span></p>'


def score_tag(card: dict | None) -> dict | None:
    """A result's percent difference for the viewers: label, colour band and value."""
    if not card:
        return None
    sc = measures.score(card)
    return {"l": measures.short(sc), "k": measures.klass(sc), "s": sc if sc is not None and sc < 1e300 else None}


def verdict(card: dict | None) -> str:
    """pass, fail or inconclusive (scoring method 2; docs/methodology/scoring_v2.md)."""
    if not card:
        return "none"
    return card.get("verdict") or ("pass" if card.get("passed") else "fail")


def badge(card: dict | None) -> str:
    return score_pill(card)


SOLVER_DOCS = {"hecras": "hecras.md", "hecras-em": "hecras.md", "hecras66": "hecras.md", "hecras66-em": "hecras.md", "openswmm-dw": "openswmm.md", "openswmm-fv": "openswmm.md",
               "openswmm6": "openswmm.md", "hydra-uds": "hydra.md", "hydra-wds": "hydra.md", "hydronet-fvm": "hydronet.md",
               "hydronet-pinn": "hydronet.md", "swmm-anuga": "coupled.md",
               "openswmm-2d": "coupled.md", "openswmm-2d-x": "coupled.md"}
KIND_WORDS = {"production": "Production software, installed from its official source and run by the suite with its defaults, except the settings each card names.",
              "research": "Research code, run with the settings of its own examples.",
              "suite": "A worked example that ships with the suite.",
              "compat": "Scored for compatibility with the current release, not for physics.",
              "submitted": "Run by others and submitted as results files; scored by the suite with the same scorer as every other run.",
              "setup": "A set-up proposed by someone who knows this software, applied by the suite to its own model files and re-run on the suite's machines."}


def solver_page(key: str, manifests: list[dict], runs: dict) -> str:
    """One model: every test it ran, with the checks and the notes."""
    s = SOLVER[key]
    mine = [(m, runs[m["test_id"]][key]) for m in manifests if key in (runs.get(m["test_id"]) or {})]
    standing = f'Ran <b>{len(mine)}</b> test{"s" if len(mine) != 1 else ""}. <a href="../profiles.html#p-{esc(key)}">Its evidence profile</a>'
    walls = sorted(w for w in (((c_.get("run") or {}).get("wall_seconds")) for _, c_ in mine) if isinstance(w, (int, float)))
    if len(walls) >= 3:
        p90 = walls[min(len(walls) - 1, int(round(0.9 * (len(walls) - 1))))]
        standing += (f'<br><span class="muted small">Run time on the finest grids: median {esc(measures.fmt_time(walls[len(walls) // 2]))}, '
                     f'90th percentile {esc(measures.fmt_time(p90))}, total {esc(measures.fmt_time(sum(walls)))} (shared CI runners; context, not evidence).</span>')
    versions = sorted({(c.get("solver") or {}).get("name", "") for _, c in mine})
    rows = []
    for m, c in mine:
        sid = sid_of(m["test_id"])
        checks = "; ".join(f'{ck["label"]} {ck["value"]}' for ck in checks_for(m, c) if ck.get("gating", True))
        note = plain_note(NOTES.get((sid, key), ""))
        rows.append(f'<tr><td><a href="../tests/{sid}.html#m-{key}"><b>{esc(story(m)["name"])}</b></a><div class="muted small">{esc(sid)}</div></td>'
                    f'<td>{score_pill(c)}<div class="muted small">{esc(evidence_kinds.EVIDENCE[evidence_kinds.evidence_of(m)]["name"])}</div></td><td class="small">{esc(checks)}{("<p class=note>" + esc(note) + "</p>") if note else ""}</td></tr>')
    doc = SOLVER_DOCS.get(key)
    doc_link = f'<p><a href="{REPO_URL}/blob/master/docs/{doc}">How it is run, and what was found</a></p>' if doc else ""
    body = f"""<div class="wrap">
<nav class="crumbs" aria-label="Breadcrumb"><a href="../solvers.html">Models</a> / {esc(s['name'])}</nav>
<section class="page-head">
  <h1><span class="sw" style="background:{s['color']}"></span>{esc(s['name'])} <small class="muted">{esc(s['sub'])}</small></h1>
  <p class="lede">{esc(s['what'])}.</p>
  <p class="muted">{esc(KIND_WORDS.get(s['kind'], ''))} {standing} Score cards from: {esc(', '.join(versions))}.</p>
  {doc_link}
  <p><a href="../compare.html?a={esc(key)}">Put {esc(s['name'])} beside another model</a></p>
</section>
{config_block(key)}
<section class="section"><h2>Every result</h2><div class="table-scroll"><table class="data"><thead><tr><th>Test</th><th>Difference, kind of evidence</th><th>Checks</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div></section>
</div>"""
    return layout(s["name"] + " " + s["sub"], body, "solvers.html", depth=1, description=f"Every benchmark result for {s['name']} ({s['sub']}).")


def compare_page(manifests: list[dict], runs: dict) -> str:
    """Two models side by side, test by test."""
    keys = SOLVERS_ORDER({k for v in runs.values() for k in v})
    models = [dict(key=k, name=series_label(k, keys) if SOLVER[k]["name"] in {SOLVER[o]["name"] for o in keys if o != k} else SOLVER[k]["name"],
                   sub=SOLVER[k]["sub"], color=SOLVER[k]["color"], kind=SOLVER[k]["kind"], tier=tier_of(k) or "") for k in keys]
    for mm in models:
        mm["full"] = mm["name"] if mm["sub"].split("·")[-1].strip() in mm["name"] else f'{mm["name"]} · {mm["sub"]}'
    tests = []
    for gkey, gname in GROUPS.items():
        for m in manifests:
            if story(m)["group"] != gkey or not runs.get(m["test_id"]):
                continue
            sid = sid_of(m["test_id"])
            res = {}
            for k, c in runs[m["test_id"]].items():
                sc = measures.score(c)
                res[k] = dict(s=sc if sc is None or sc < 1e300 else 1e300, l=measures.label(sc), k=measures.klass(sc),
                              c=[[ck["label"], ck["value"], ck["state"], ck["limit"]] for ck in checks_for(m, c) if ck.get("gating", True)],
                              n=NOTES.get((sid, k), ""))
            tests.append(dict(sid=sid, name=story(m)["name"], group=gname, r=res))
    data = dict(models=models, tests=tests)
    opts = "".join(f'<option value="{esc(mm["key"])}">{esc(mm["full"])}</option>' for mm in models)
    body = f"""<div class="wrap">
<section class="page-head">
  <h1>Two models side by side</h1>
  <p class="lede">Pick two models to see their results side by side on the tests both ran, each with its configuration tier. Nothing is added up: a difference on one test says nothing about another, and results of different tiers were set up under different rules.</p>
</section>
<div class="cmp-pick">
  <label>Model A<select id="cmp-a">{opts}</select></label>
  <span class="vs" aria-hidden="true">vs</span>
  <label>Model B<select id="cmp-b">{opts}</select></label>
  <button type="button" class="pill" id="cmp-swap">Swap</button>
</div>
<div id="cmp-summary" class="cmp-summary" aria-live="polite"></div>
<div class="table-scroll"><table class="data cmp" id="cmp-table"><thead><tr><th>Test</th><th id="cmp-ha">A</th><th id="cmp-hb">B</th></tr></thead><tbody></tbody></table></div>
<p class="small" id="cmp-only"></p>
</div>
{json_script("cmp-data", data)}"""
    script = """<script>
(function(){var D=JSON.parse(document.getElementById('cmp-data').textContent),A=document.getElementById('cmp-a'),B=document.getElementById('cmp-b');
var M={};D.models.forEach(function(m){M[m.key]=m;});
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
var q=new URLSearchParams(location.search);A.value=M[q.get('a')]?q.get('a'):(M['swmm524']?'swmm524':D.models[0].key);
B.value=M[q.get('b')]?q.get('b'):(M['openswmm-fv']?'openswmm-fv':D.models[1].key);
function cell(r,m){var dm=' data-m="'+esc(m)+'"';if(!r)return '<td class="muted"'+dm+'>not run</td>';var h='<td'+dm+'><span class="score '+r.k+'">'+esc(r.l)+'</span><ul class="cmp-checks">';
r.c.forEach(function(c){h+='<li class="'+c[2]+'">'+esc(c[0])+': '+esc(c[1])+(c[3]?' <span class="muted">('+esc(c[3])+')</span>':'')+'</li>';});return h+'</ul></td>';}
function draw(){var a=A.value,b=B.value,both=[],onlyA=0,onlyB=0;
history.replaceState(null,'','?a='+encodeURIComponent(a)+'&b='+encodeURIComponent(b));
document.getElementById('cmp-ha').textContent=M[a].full+(M[a].tier?' ('+M[a].tier+')':'');document.getElementById('cmp-hb').textContent=M[b].full+(M[b].tier?' ('+M[b].tier+')':'');
D.tests.forEach(function(t){var ra=t.r[a],rb=t.r[b];if(ra&&rb)both.push(t);else if(ra)onlyA++;else if(rb)onlyB++;});
var rows='';both.forEach(function(t){rows+='<tr><th scope="row"><a href="tests/'+esc(t.sid)+'.html">'+esc(t.name)+'</a><small>'+esc(t.sid)+' · '+esc(t.group)+'</small></th>'+cell(t.r[a],M[a].name)+cell(t.r[b],M[b].name)+'</tr>';});
document.querySelector('#cmp-table tbody').innerHTML=rows||'<tr><td colspan="3">These two models have no test in common yet.</td></tr>';
var n=both.length;document.getElementById('cmp-summary').innerHTML=n?('<div><b>'+n+'</b><span>tests both ran</span></div>'+(M[a].tier!==M[b].tier?'<div class="hl"><b>'+esc(M[a].tier||'?')+' vs '+esc(M[b].tier||'?')+'</b><span>different configuration tiers: set up under different rules</span></div>':'')):'';
document.getElementById('cmp-only').textContent=(onlyA||onlyB)?('Not compared: '+onlyA+' test(s) only '+M[a].name+' ran, '+onlyB+' only '+M[b].name+' ran.'):'';}
A.addEventListener('change',draw);B.addEventListener('change',draw);
document.getElementById('cmp-swap').addEventListener('click',function(){var t=A.value;A.value=B.value;B.value=t;draw();});draw();})();
</script>"""
    return layout("Two models side by side", body, "solvers.html", scripts=script, description="Two benchmark models side by side, test by test.")


def solvers_index(manifests: list[dict], runs: dict) -> str:
    keys = SOLVERS_ORDER({k for v in runs.values() for k in v})
    groups = [("production", "Production software"), ("setup", "Proposed set-ups, re-run by the suite"), ("submitted", "Submitted results"),
              ("research", "Research codes"), ("suite", "Worked examples"), ("compat", "Compatibility")]
    out = []
    for kind, title in groups:
        ks = [k for k in keys if SOLVER[k]["kind"] == kind]
        if not ks:
            continue
        lis = []
        for k in ks:
            n = sum(1 for by in runs.values() if k in by)
            lis.append(f'<li><a href="solvers/{k}.html"><span class="sw" style="background:{SOLVER[k]["color"]}"></span><b>{esc(SOLVER[k]["name"])}</b> '
                       f'<span class="muted">{esc(SOLVER[k]["sub"])}</span></a> {tier_badge(k)} — {n} test{"s" if n != 1 else ""}</li>')
        out.append(f'<section class="section"><h2>{title}</h2><p class="muted">{esc(KIND_WORDS[kind])}</p><ul class="waitlist">{"".join(lis)}</ul></section>')
    body = f"""<div class="wrap"><section class="page-head"><h1>Models</h1>
<p class="lede">Every model run on the benchmark, with how it was set up and all of its results on one page. <a href="profiles.html">Evidence profiles</a> · <a href="compare.html">Two models side by side</a></p></section>{''.join(out)}</div>"""
    return layout("Models", body, "solvers.html", description="Every model scored on the benchmark.")


def json_script(id_: str, data: Any) -> str:
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/json" id="{id_}">{text}</script>'


# ── home ────────────────────────────────────────────────────────────────────


def _ritter_hero() -> str:
    """The dam-break test drawn as the test itself: the water before (dashed), the dam, and the exact surface as it runs."""
    return """<svg viewBox="0 0 600 262" role="img" aria-label="The dam-break test: 1 m of still water held by a dam over a dry, flat bed; the dam is removed and the exact water surface runs out over the bed" id="hero-svg">
  <rect x="20" y="220" width="560" height="6" fill="var(--bed)"></rect>
  <rect x="20" y="60" width="280" height="160" fill="none" stroke="var(--water-ink)" stroke-width="1.5" stroke-dasharray="5 4"></rect>
  <path id="hero-water" d="M20,220 L20,60 L300,60 L300,220 Z" fill="var(--water)" fill-opacity="0.3" stroke="var(--water-ink)" stroke-width="2.5" stroke-linejoin="round"></path>
  <line x1="300" x2="300" y1="34" y2="220" stroke="var(--bed)" stroke-width="1.5"></line>
  <text x="28" y="52" font-size="13" fill="var(--ink)">before: 1 m of still water</text>
  <text x="306" y="44" font-size="13" fill="var(--ink-2)">dam removed at t = 0</text>
  <text x="440" y="246" text-anchor="middle" font-size="13" fill="var(--ink-2)">dry, flat, frictionless bed</text>
  <text x="580" y="24" text-anchor="end" font-size="15" font-weight="600" fill="var(--ink)" id="hero-t">t = 0 s</text>
</svg>"""


def home_page(manifests: list[dict], runs: dict, census, parity, evidence: dict) -> str:
    n_tests = len(manifests)
    solvers_seen = {k for r in runs.values() for k in r}
    families = {SOLVER[k]["name"].split(" ")[0] for k in solvers_seen if k in SOLVER}
    prod = [SOLVER[k]["name"] for k in SOLVERS_ORDER(solvers_seen) if SOLVER[k]["kind"] == "production"]
    prod_names = sorted({p.split(" ")[0] for p in prod}, key=lambda s: [x["name"].split(" ")[0] for x in SOLVERS].index(s))
    n_models = len(census) if census is not None else 0
    n_runs = sum(1 for r in runs.values() for k in r if SOLVER.get(k, {}).get("kind") != "suite")
    families = {SOLVER[k]["name"].split(" ")[0] for k in solvers_seen if k in SOLVER and SOLVER[k]["kind"] != "suite"}
    # findings
    fronts = {}
    for k, c in (runs.get("A1F-010_ritter_dry_bed_dambreak") or {}).items():
        if SOLVER.get(k, {}).get("kind") != "production":
            continue
        for r in c.get("criteria_results", []):
            if r["id"] == "volume_front" and r.get("observed") is not None:
                fronts[k] = abs(r["observed"])
    cards = []
    if fronts:
        order = sorted(fronts, key=lambda k: fronts[k])
        best, worst = order[0], order[-1]
        travel = (difference.scale_for("A1F-010", "volume_front") or (376.0,))[0]
        cards.append(f"""<a class="finding" href="tests/A1F-010.html">
  <div class="num">{nice(fronts[best], 2)}–{nice(fronts[worst], 2)} m</div>
  <b>The dam-break front splits the field</b>
  <p>A minute after the classic dam break, production codes put the flood front between {nice(fronts[best], 2)} m ({esc(SOLVER[best]["name"])}) and {nice(fronts[worst], 2)} m ({esc(SOLVER[worst]["name"])}) from the exact one: {nice(100 * fronts[best] / travel, 2)} % to {nice(100 * fronts[worst] / travel, 2)} % of the {nice(travel, 3)} m it travels.</p>
</a>""")
    if "hecras66" in (runs.get("A1F-001_macdonald_m1_backwater") or {}):
        cards.append("""<a class="finding" href="tests/A1F-001.html">
  <div class="num">0.001 ft</div>
  <b>HEC-RAS rounds its inputs</b>
  <p>HEC-RAS 6.6 stores elevations to the nearest thousandth of a foot, even in a metric model. Its backwater error is tiny (0.1 mm) but cannot shrink on finer grids.</p>
</a>""")
    for summ, df in parity or []:
        if summ.get("tier") == "nightly" and summ.get("candidate") == "swmm-5.1.15":
            sc = df[df["status"] == "scored"]
            same = int((sc["worst_pct"].abs() == 0).sum())
            pct = 100 * same / max(len(sc), 1)
            cards.append(f"""<a class="finding" href="corpus.html">
  <div class="num cool">{pct:.0f} %</div>
  <b>SWMM 5.1 and 5.2 mostly agree</b>
  <p>{same} of {len(sc)} real models give identical results. Pumps, green roofs and groundwater are where the versions part ways.</p>
</a>""")
    xb = [c for v in evidence.values() for c in v if not c.get("passed")]
    if xb:
        worst = max((abs(r["observed"]) for c in xb for r in c["criteria_results"] if r.get("observed") is not None and r["threshold"].get("units") == "%"), default=None)
        if worst:
            cards.append(f"""<a class="finding" href="tests/B-RTC-001.html">
  <div class="num">{nice(worst, 2)} %</div>
  <b>Two builds of SWMM 5.2.4 disagree</b>
  <p>The official Windows release and the Python build give different peak depths on a pump station run by control rules.</p>
</a>""")
    fv = (runs.get("A1F-011_stoker_wet_bed_dambreak") or {})
    if fv.get("openswmm-fv", {}).get("passed") and not fv.get("swmm524", {"passed": True}).get("passed"):
        cards.insert(1, """<a class="finding" href="tests/A1F-011.html">
  <div class="num cool">SWMM 6</div>
  <b>OpenSWMM 6's new routing gets the bore SWMM 5 misses</b>
  <p>On a dam break into shallow water, HydroCouple's finite-volume routing gets the bore right and converges; SWMM's classic dynamic wave, in both 5.2.4 and 6, does not.</p>
</a>""")
    findings = "".join(cards[:4])
    kinds_html = "".join(
        f'<div class="card"><div class="label">{esc(v["name"])}</div><p>The truth: {esc(v["truth"])}. A difference means {esc(v["a_miss_means"])}.</p>'
        f'<p class="small muted">{plural(sum(1 for m in manifests if m["status"] != "draft" and evidence_kinds.evidence_of(m) == k_), "test")}</p></div>'
        for k_, v in evidence_kinds.EVIDENCE.items())
    by_sid = {sid_of(m["test_id"]): m for m in manifests}
    featured = ["A1F-010", "A2C-EA4", "A1F-042", "A1D-002", "A12-012", "A1P-020", "B-RTC-001"]
    tcards = "".join(test_card(by_sid[s_], runs) for s_ in featured if s_ in by_sid)
    n_live = sum(1 for m in manifests if m["status"] != "draft")
    tcards += (f'<a class="card more-card" href="results.html"><div><b>{n_live}</b><span>tests with a known right answer</span></div>'
               f'<div class="more-groups">{"".join(f"<span>{esc(v)}</span>" for v in GROUPS.values())}</div>'
               f'<span class="more-link">Browse every test</span></a>')
    live = [m for m in manifests if m["status"] != "draft"]
    order_ix = {s_: i for i, s_ in enumerate(featured)}
    live.sort(key=lambda m: (order_ix.get(sid_of(m["test_id"]), len(featured)), list(GROUPS).index(story(m)["group"]) if story(m)["group"] in GROUPS else 99, m["test_id"]))
    tiles = "".join(test_card(m, runs, compact=True) for m in live)
    groups_present = [g for g in GROUPS if any(story(m)["group"] == g for m in live)]
    chips = (f'<button type="button" class="chip" aria-pressed="true" data-chip="all">All {n_live}</button>'
             + "".join(f'<button type="button" class="chip" aria-pressed="false" data-chip="{g}">{esc(GROUPS[g])}</button>' for g in groups_present))
    kinds_dl = "".join(
        f'<div><dt>{esc(v["name"])}</dt><dd>Compared with {esc(v["truth"])}. '
        f'<span class="muted">{plural(sum(1 for m in manifests if m["status"] != "draft" and evidence_kinds.evidence_of(m) == k_), "test")}</span></dd></div>'
        for k_, v in evidence_kinds.EVIDENCE.items())
    built = datetime.now(timezone.utc).strftime("%d %b %Y")
    body = f"""
<div class="status-strip"><div class="wrap">
  <div><span>Last built</span><b>{built}</b></div>
  <div><span>Tests ready to run</span><b>{n_live}, and {n_tests - n_live} waiting on data</b></div>
  <div><span>Programs re-run on new releases</span><b>{len(families)}</b></div>
  <div><span>Protocol</span><b>Evidence {difference.PROTOCOL_VERSION}, scorer {difference.METHOD_VERSION}</b></div>
</div></div>
<div class="wrap">
<section class="home-hero">
  <div>
    <h1>A benchmark suite for water models</h1>
    <p class="lede">{n_live} tests for flood, river, drainage and water-network models. Each one isolates something a model must get right on a real project, from a sewer running full to a dam failing, and each has a known right answer.</p>
    <div class="btns"><a class="btn primary" href="results.html">Browse the tests</a><a class="btn ghost" href="score.html">Run a test on your model</a></div>
  </div>
  <figure class="hero-fig">
    <figcaption><b>Dam break onto dry ground: the test, and its exact answer</b><a href="tests/A1F-010.html">A1F-010</a></figcaption>
    {_ritter_hero()}
  </figure>
</section>
<section class="steps-row" aria-label="How a test works">
  <ol>
    <li><b>Same inputs</b><span>Every model gets identical terrain, flows and settings, each file fixed by a fingerprint.</span></li>
    <li><b>A known right answer</b><span>An exact solution, a laboratory measurement, or a pinned reference engine.</span></li>
    <li><b>A result anyone can re-run</b><span>Each result is a percent difference, re-run on a schedule, with the set-up behind it.</span></li>
  </ol>
</section>
<section class="section tight" id="tests">
  <div class="head-row"><h2>The tests</h2><a href="results.html">See every result</a></div>
  <div class="chips" role="group" aria-label="Show tests for one kind of flow">{chips}</div>
  <div class="tile-grid" id="home-tiles">{tiles}</div>
  <dl class="kinds">{kinds_dl}</dl>
</section>
</div>
<section class="dark section">
  <div class="wrap">
    <div class="head-row"><h2>What the tests found</h2><a href="results.html">All results</a></div>
    <div class="grid two">{findings}</div>
  </div>
</section>
<div class="wrap">
<section class="section tight">
  <p class="muted">Want the full method: convergence rates, what each difference is measured against, the audit log? <a href="how-it-works.html">Read how it works</a>.</p>
</section>
</div>"""
    script = """<script>
(function(){var p=document.getElementById('hero-water'),tl=document.getElementById('hero-t');if(!p)return;
var g=9.81,h0=1,x0=1000,c0=Math.sqrt(g*h0),t=0,red=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
function depth(x,t){if(t<=0)return x<=x0?h0:0;if(x<=x0-c0*t)return h0;if(x>=x0+2*c0*t)return 0;var a=2*c0-(x-x0)/t;return a*a/(9*g);}
function draw(){var tt=Math.min(t,60),d='M20,220 ';for(var x=400;x<=1600;x+=6){d+='L'+(20+(x-400)/1200*560).toFixed(1)+','+(220-depth(x,tt)*160).toFixed(1)+' ';}
p.setAttribute('d',d+'L580,220 Z');tl.textContent='t = '+tt.toFixed(0)+' s';}
if(red){t=40;draw();return;}
setInterval(function(){t=t>=72?0:t+0.4;draw();},50);draw();})();
(function(){var chips=document.querySelectorAll('.chips .chip'),tiles=document.querySelectorAll('#home-tiles [data-group]');
chips.forEach(function(c){c.addEventListener('click',function(){var g=c.getAttribute('data-chip');
chips.forEach(function(o){o.setAttribute('aria-pressed',o===c?'true':'false');});
tiles.forEach(function(t){t.hidden=!(g==='all'||t.getAttribute('data-group')===g);});});});})();
</script>"""
    return layout(SITE_NAME, body, "index.html", scripts=script)


TIER_WORDS = {"T0": "T0: engine defaults", "T1": "T1: developer's published guidance", "T2": "T2: expert settings, named on the model page"}
TIER_LEGEND = ('<p class="tier-legend small muted"><b>T0</b> engine defaults · <b>T1</b> the developer\'s published guidance · '
               '<b>T2</b> expert settings, each named on the model page. Percentages are each result\'s difference from the right answer.</p>')


def test_card(m: dict, runs: dict, up: str = "", status_text: str | None = None, compact: bool = False) -> str:
    """A tile for one test: picture, topic, question and how the models did.

    compact: the home page's tile, which explains the test (picture, question, what a model must do)
    and keeps the results to one line."""
    sid = sid_of(m["test_id"])
    st = story(m)
    by = runs.get(m["test_id"]) or {}
    scored = [k for k in by if SOLVER.get(k, {}).get("kind") != "compat" or m["track"] == "B"]
    if compact:
        rows_ = [r for r in ORDER({k: by[k] for k in scored})] if scored else []
        real_ = [r for r in rows_ if SOLVER[r["key"]]["kind"] != "suite"] or rows_
        must = (st.get("must") or [""])[0]
        must = must[:1].upper() + must[1:] if must else ""
        res = (f'{plural(len(real_), "model")} run' if real_ else "Not run yet")
        best = [r["score"] for r in real_ if r.get("score") is not None]
        if best:
            res += f', closest {esc(measures.short(min(best, key=abs)))}'
        return (f'<a class="card test-card compact" href="{up}tests/{sid}.html" data-group="{st["group"]}">{tile_svg(sid)}'
                f'<div class="body"><div class="tc-kick"><span>{esc(GROUPS.get(st["group"], ""))}</span><span>{esc(sid)}</span></div>'
                f'<h3>{esc(st["name"])}</h3><p class="tc-q">{esc(st["question"])}</p>'
                + (f'<p class="tc-must">Passes if it can {esc(must[:1].lower() + must[1:])}.</p>' if must else "")
                + f'<div class="tc-result">{res}</div></div></a>')
    if status_text:
        score = f'<div class="tc-score">{esc(status_text)}</div>'
    elif scored:
        n = len(scored)
        rows = ORDER({k: by[k] for k in scored})
        # real software first; the suite's own worked examples only when nothing else ran
        real = [r for r in rows if SOLVER[r["key"]]["kind"] != "suite"]
        rows = real or rows
        n = len(rows)
        # the models on the test (up to six), by configuration tier, with each one's difference
        shown_rows = rows[:6]
        names = [SOLVER[r["key"]]["name"] for r in shown_rows]
        def _label(k: str) -> str:
            s_ = SOLVER[k]
            if names.count(s_["name"]) > 1 or s_["kind"] == "compat":
                return f'{s_["name"]} · {s_["sub"].split("·")[-1].strip()}'
            return s_["name"]
        lis = "".join(
            f'<li title="{esc(SOLVER[r["key"]]["name"] + " " + SOLVER[r["key"]]["sub"])} · {esc(TIER_WORDS.get(r["tier"] or "", ""))}">'
            f'<span class="tc-rk">{esc(r["tier"] or "")}</span>'
            f'<span class="sw" style="background:{esc(SOLVER[r["key"]]["color"])}"></span>'
            f'<span class="tc-nm">{esc(_label(r["key"]))}</span>'
            f'<span class="lb-cell {measures.klass(r["score"])}">{esc(measures.short(r["score"]))}</span></li>' for r in shown_rows)
        more = f'<li class="tc-more">and {n - len(shown_rows)} more</li>' if n > len(shown_rows) else ""
        score = f'<div class="tc-score"><ol class="tc-board" aria-label="{n} model{"s" if n != 1 else ""} on this test">{lis}{more}</ol></div>'
    else:
        score = '<div class="tc-score">Not run yet</div>'
    return (f'<a class="card test-card" href="{up}tests/{sid}.html" data-group="{st["group"]}">{tile_svg(sid)}'
            f'<div class="body"><div class="tc-kick"><span>{esc(GROUPS.get(st["group"], ""))}</span><span>{esc(sid)}</span></div>'
            + (f'<div class="tc-proved" title="{esc(PROOF_TITLE)}">Reference proved in Lean</div>' if sid in proofs()[1] else "")
            + f'<h3>{esc(st["name"])}</h3><p>{esc(st["question"])}</p>{score}</div></a>')


def _short_need(text: str) -> str:
    t = text.split(";")[0].split(" (")[0].strip()
    return t if len(t) <= 70 else t[:68].rsplit(" ", 1)[0] + "…"


def _holder(m: dict) -> str:
    """Who holds the missing data, from the first pending input or the reference."""
    for e in m["inputs"]:
        if e.get("pending"):
            return e["pending"].get("obtain_from", "")
    return (m.get("reference") or {}).get("obtain_from", "")


def _holder_html(holder: str) -> str:
    """Who holds the data, with any bare web address turned into a short link."""
    import re as _re

    def link(mt: "_re.Match[str]") -> str:
        url = mt.group(0).rstrip(".,;)")
        host = _re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
        label = "DOI " + url.split("doi.org/")[1] if "doi.org/" in url else host
        return f'<a href="{esc(url)}">{esc(label)}</a>'

    return _re.sub(r"https?://\S+", link, esc(holder))


def in_preparation(drafts: list[dict]) -> str:
    """The tests defined but waiting on data: what is missing and who holds it."""
    if not drafts:
        return ""
    items = []
    for m in drafts:
        sid = sid_of(m["test_id"])
        holder = _holder(m)
        items.append(f'<li class="prep-item"><a href="tests/{sid}.html"><b>{esc(story(m)["name"])}</b></a> <span class="muted small">{esc(sid)}</span>'
                     f'<div class="small">Needs: {esc(_need(m))}.</div>'
                     + (f'<div class="small muted">Held by: {_holder_html(holder)}</div>' if holder else "") + "</li>")
    return f"""<section class="tile-group prep" data-group="prep" id="in-preparation">
  <h3>In preparation: {len(drafts)} tests waiting on data</h3>
  <p class="muted">Defined, with their physics, inputs and scoring written, but each needs measurements or geometry that its owners have to release. If you hold one of these datasets, or know who does, <a href="{REPO_URL}/issues/new?title=Data%20for%20a%20test%20in%20preparation">tell us</a>.</p>
  <ul class="prep-list">{''.join(items)}</ul>
</section>"""


def test_gallery(manifests: list[dict], runs: dict, drafts_need=None) -> str:
    """Every test as a tile, grouped by topic."""
    out = []
    for gkey, gname in GROUPS.items():
        ms = [m for m in manifests if story(m)["group"] == gkey]
        if not ms:
            continue
        cards = "".join(test_card(m, runs, status_text=("Waiting on data: " + _short_need(drafts_need(m)) if m["status"] == "draft"
                                                         and not runs.get(m["test_id"]) and drafts_need else None)) for m in ms)
        out.append(f'<section class="tile-group" data-group="{gkey}"><h3>{esc(gname)}</h3><p class="muted">{esc(GROUP_BLURBS.get(gkey, ""))}</p>'
                   f'<div class="grid narrow">{cards}</div></section>')
    return "".join(out)


def SOLVERS_ORDER(keys) -> list[str]:
    """Registry order; a proposed set-up comes straight after the model it starts from."""
    out = [s["key"] for s in SOLVERS if s["key"] in keys and s["kind"] != "setup"]
    for s in SOLVERS:
        if s["key"] in keys and s["kind"] == "setup":
            i = out.index(s["base"]) + 1 if s.get("base") in out else len(out)
            while i < len(out) and SOLVER[out[i]]["kind"] == "setup" and SOLVER[out[i]].get("base") == s.get("base"):
                i += 1
            out.insert(i, s["key"])
    return out


# ── tests and results ───────────────────────────────────────────────────────


def results_page(manifests: list[dict], runs: dict, parity, census) -> str:
    shown = [m for m in manifests if m["status"] != "draft" or runs.get(m["test_id"])]
    drafts = [m for m in manifests if m not in shown]
    cols = SOLVERS_ORDER({k for m in shown for k in (runs.get(m["test_id"]) or {})})
    head = "".join(f'<th scope="col"><a href="solvers/{k}.html">{esc(SOLVER[k]["name"])}</a><small>{esc(SOLVER[k]["sub"])}</small></th>' for k in cols)
    cells: dict[str, dict] = {}
    rows = []
    for gkey, gname in GROUPS.items():
        group = [m for m in shown if story(m)["group"] == gkey]
        if not group:
            continue
        rows.append(f'<tr class="group-row" data-group="{gkey}"><th colspan="{len(cols) + 1}">{esc(gname)}</th></tr>')
        for m in group:
            sid = sid_of(m["test_id"])
            st = story(m)
            tds = []
            for k in cols:
                c = (runs.get(m["test_id"]) or {}).get(k)
                if c is None:
                    tds.append('<td><span class="notrun" aria-label="not run">—</span></td>')
                    continue
                cid = f"{sid}|{k}"
                sc = measures.score(c)
                cells[cid] = dict(test=st["name"], sid=sid, solver=f'{SOLVER[k]["name"]} · {SOLVER[k]["sub"]}', label=measures.label(sc),
                                  cls=measures.klass(sc), tier=tier_of(k) or "", checks=checks_for(m, c), note=plain_note(NOTES.get((sid, k), "")))
                label = f'{st["name"]}, {SOLVER[k]["name"]} {SOLVER[k]["sub"]}: {measures.label(sc)}'
                tds.append(f'<td><button type="button" class="cellbtn {measures.klass(sc)}" data-cell="{esc(cid)}" aria-pressed="false" aria-label="{esc(label)}">{esc(measures.short(sc))}</button></td>')
            rows.append(f'<tr data-group="{gkey}"><th scope="row"><a href="tests/{sid}.html">{esc(st["name"])}</a><small>{esc(sid)}</small></th>{"".join(tds)}</tr>')
    filters = '<button type="button" class="pill" data-filter="all" aria-pressed="true">All tests</button>' + "".join(
        f'<button type="button" class="pill" data-filter="{k}" aria-pressed="false">{esc(v)}</button>' for k, v in GROUPS.items()
        if any(story(m)["group"] == k for m in shown))
    first = "A1F-010|telemac" if "A1F-010|telemac" in cells else next(iter(cells), None)
    panel = _panel_html(cells.get(first)) if first else ""
    # corpus parity bars, one per candidate engine
    corpus = ""
    bars_html = []
    n_models = 0
    labels = {"swmm-5.1.15": "SWMM 5.1.15", "openswmm-6": "OpenSWMM Engine v6", "openswmm-6-fv": "OpenSWMM v6 finite volume", "hydra": "Hydra 17"}
    for summ, df in sorted(parity or [], key=lambda p: p[0].get("candidate") != "swmm-5.1.15"):
        if summ.get("tier") != "nightly":
            continue
        n_models = max(n_models, int(summ["models"]))
        sc = df[df["status"] == "scored"]
        w = sc["worst_pct"].abs()
        # Theme tokens, so the bar follows light and dark mode: differences in the contour-brown ramp.
        parts = [(int((w == 0).sum()), "var(--pass)", "identical"), (int(((w > 0) & (w <= 1)).sum()), "var(--div-2)", "within 1 %"),
                 (int(((w > 1) & (w <= 5)).sum()), "var(--div-1)", "1–5 %"), (int((w > 5).sum()), "var(--div-0)", "over 5 %"),
                 (int(len(df) - len(sc)), "var(--draft)", "could not run or nothing to compare")]
        ink = {"var(--pass)": "var(--paper)", "var(--div-0)": "var(--paper)"}
        bar = "".join(f'<div style="flex:{n} 1 0;background:{col};color:{ink.get(col, "var(--ink)")}">{n if n > 40 else ""}</div>' for n, col, _ in parts if n)
        key = "".join(f'<span><span class="sw" style="background:{col}"></span>{lab}</span>' for _, col, lab in parts)
        aria = ", ".join(f"{n} {lab}" for n, _, lab in parts)
        name = labels.get(summ["candidate"], summ["candidate"])
        bars_html.append(f'<p style="margin:14px 0 6px"><b>{esc(name)}</b></p><div class="bar" role="img" aria-label="{esc(name)}: {esc(aria)}">{bar}</div>')
    if bars_html:
        corpus = f"""<div class="card" style="flex:1 1 520px;min-width:0">
  <h2 style="font-size:22px">SWMM compatibility across real models</h2>
  <p class="muted">Other SWMM engines compared with EPA SWMM 5.2.4 on {n_models} models from the HydroCouple collection, node by node and pipe by pipe.</p>
  {''.join(bars_html)}
  <div class="keyrow">{key}</div>
  <p style="margin:16px 0 0">Biggest differences are in pump models, green roofs and groundwater: real changes between engines, not noise. <a href="corpus.html#parity">See the corpus</a></p>
</div>"""
    wait = ""  # the tests waiting on data have their own section under the gallery (in_preparation)
    prod_list = ", ".join(SOLVER[k]["name"] + (" " + SOLVER[k]["sub"].split("·")[-1].strip() if k.startswith("lisflood") else "") for k in cols if SOLVER[k]["kind"] == "production")
    subs = [k for k in cols if SOLVER[k]["kind"] == "submitted"]
    if subs:
        items = "".join(
            f'<li><b>{esc(SOLVER[k]["name"])}</b> <span class="muted">{esc(SOLVER[k]["sub"])}</span>: '
            f'{sum(1 for m in shown if k in (runs.get(m["test_id"]) or {}))} tests</li>' for k in subs)
        submitted = f"""<div class="card" style="flex:1 1 340px;min-width:0">
  <h2 style="font-size:22px">Submitted results</h2>
  <p class="muted">Run by the solver's developer or user and submitted as results files; the suite scores them with the same scorer as every other run.</p>
  <ul class="waitlist">{items}</ul>
  <p style="margin:12px 0 0"><a href="{REPO_URL}/blob/master/docs/submitting.md">Submit yours</a></p>
</div>"""
    else:
        submitted = f"""<div class="card" style="flex:1 1 340px;min-width:0">
  <h2 style="font-size:22px">Submitted results</h2>
  <p class="muted">None yet. Commercial codes the suite cannot run itself (TUFLOW, MIKE, InfoWorks ICM, Flood Modeller and others) can be run by their developers or users, who submit the results files; the suite scores them with the same limits as everything here.</p>
  <p style="margin:12px 0 0"><a href="{REPO_URL}/blob/master/docs/submitting.md">How to submit results</a></p>
</div>"""
    body = f"""
<div class="wrap">
<section class="page-head">
  <h1>Tests and results</h1>
  <p class="lede">Every model runs the same inputs. Each result shows its percent difference from the right answer, the kind of evidence behind that answer, and how the model was set up. <a href="profiles.html">Evidence profiles by model</a></p>
</section>
<div class="filters" role="group" aria-label="Filter tests">{filters}
  <div class="view-toggle" role="group" aria-label="View"><button type="button" data-view="cards" aria-pressed="true">Cards</button><button type="button" data-view="table" aria-pressed="false">Table</button></div>
  </div>
</div>{TIER_LEGEND}
<div id="view-cards">{test_gallery(shown, runs, _need)}{in_preparation(drafts)}</div>
<div id="view-table">
<aside class="card panel" aria-live="polite" id="panel">{panel}</aside>
<div class="matrix-wrap">
  <table class="matrix" id="matrix">
    <thead><tr><th scope="col" class="test-col">Test</th>{head}</tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
</div>
</div>
<p class="small" style="margin-top:14px;max-width:90ch">Production software is installed from its official source and run with its defaults, except the settings named on its model page (a time-step limit, output points, an iteration tolerance). Research codes are run with the settings of their own examples. Previous releases (SWMM 5.1.15, HEC-RAS 6.6, EPANET 2.0) are compared with the current ones for compatibility, not for physics. The suite's own worked examples (Demo 1D, Demo 2D) appear only on test pages. Results marked <i>submitted by …</i> were run by others and scored here.</p>
<section class="section" style="display:flex;flex-wrap:wrap;gap:20px;align-items:stretch">{corpus}{wait}{submitted}</section>
</div>
{json_script("cells", cells)}"""
    script = """<script>
(function(){var data=JSON.parse(document.getElementById('cells').textContent),panel=document.getElementById('panel');
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function render(id){var c=data[id];if(!c)return;var h='<div class="kicker">Selected result</div><div class="title">'+esc(c.test)+'</div><div class="solver">'+esc(c.solver)+'</div>'+
('<span class="score '+c.cls+'">'+esc(c.label)+'</span> <span class="tier">'+esc(c.tier||'')+'</span>')+'<ul class="checks">';
c.checks.forEach(function(k){var sy={m:'•',info:'·'}[k.state]||'•',al={m:'counted',info:'reported only'}[k.state]||'';h+='<li><span class="'+k.state+'" aria-label="'+al+'">'+sy+'</span><span><b>'+esc(k.label)+':</b> '+esc(k.value)+' <span class="muted">('+esc(k.limit)+')</span></span></li>';});
h+='</ul>'+(c.note?'<p class="small">'+esc(c.note)+'</p>':'')+'<a href="tests/'+esc(c.sid)+'.html#m-'+esc(id.split('|')[1])+'" style="font-weight:600">Open the test</a>'+
%LEGEND%;
panel.innerHTML=h;var rc=panel.getBoundingClientRect();if(rc.top<60||rc.top>innerHeight-80)panel.scrollIntoView({behavior:'smooth',block:'start'});document.querySelectorAll('.cellbtn').forEach(function(b){b.setAttribute('aria-pressed',b.dataset.cell===id?'true':'false');});}
document.querySelectorAll('.cellbtn').forEach(function(b){b.addEventListener('click',function(){render(b.dataset.cell);try{history.replaceState(null,'','#cell='+encodeURIComponent(b.dataset.cell));}catch(e){}});});
var first=document.querySelector('.cellbtn[data-cell="'+(%FIRST%)+'"]');if(first)first.setAttribute('aria-pressed','true');
document.querySelectorAll('[data-filter]').forEach(function(f){f.addEventListener('click',function(){var g=f.dataset.filter;
document.querySelectorAll('[data-filter]').forEach(function(o){o.setAttribute('aria-pressed',o===f?'true':'false');});
document.querySelectorAll('#matrix tbody tr, .tile-group').forEach(function(r){r.hidden=!(g==='all'||r.dataset.group===g);});});});
var vc=document.getElementById('view-cards'),vt=document.getElementById('view-table');
function view(v){vc.hidden=v!=='cards';vt.hidden=v!=='table';document.querySelectorAll('[data-view]').forEach(function(b){b.setAttribute('aria-pressed',b.dataset.view===v?'true':'false');});try{localStorage.setItem('ohb-view',v);}catch(e){}}
var saved=null;try{saved=localStorage.getItem('ohb-view');}catch(e){}
if(location.hash==='#table')saved='table';
var hc=decodeURIComponent(location.hash).match(/^#cell=(.+)$/);
if(hc&&data[hc[1]]){saved='table';setTimeout(function(){render(hc[1]);var b=document.querySelector('.cellbtn[data-cell="'+hc[1]+'"]');if(b)b.scrollIntoView({block:'center'});},0);}
view(saved==='table'?'table':'cards');
document.querySelectorAll('[data-view]').forEach(function(b){b.addEventListener('click',function(){view(b.dataset.view);});});})();
</script>""".replace("%FIRST%", json.dumps(first or "")).replace("%LEGEND%", json.dumps(SCORE_LEGEND))
    return layout("Tests and results", body, "results.html", scripts=script,
                  description="How close each flood, river, drainage and network model gets to the right answer on every test.")


SCORE_LEGEND = ('<div class="legend-mini score-legend"><span>Percent difference from the right answer (shading for reading only, not a verdict):</span>'
                + "".join(f'<span><i class="score {k}">{esc(t)}</i></span>' for _, k, t in measures.BANDS)
                + '<span><b style="color:var(--draft)">—</b> not run</span></div>')


def _panel_html(c: dict | None) -> str:
    if not c:
        return ""
    checks = "".join(f'<li><span class="{k["state"]}" aria-label="{ {"m": "counted", "info": "reported only"}.get(k["state"], "") }">{SYM[k["state"]]}</span>'
                     f'<span><b>{esc(k["label"])}:</b> {esc(k["value"])} <span class="muted">({esc(k["limit"])})</span></span></li>' for k in c["checks"])
    return (f'<div class="kicker">Selected result</div><div class="title">{esc(c["test"])}</div><div class="solver">{esc(c["solver"])}</div>'
            f'<span class="score {c["cls"]}">{esc(c["label"])}</span> <span class="tier">{esc(c["tier"])}</span>'
            f'<ul class="checks">{checks}</ul>' + (f'<p class="small">{esc(c["note"])}</p>' if c["note"] else "")
            + f'<a href="tests/{esc(c["sid"])}.html" style="font-weight:600">Open the test</a>' + SCORE_LEGEND)


def _need(m: dict) -> str:
    pend = [e for e in m["inputs"] if e.get("pending")]
    if pend:
        return pend[0]["pending"]["reason"].split(". ")[0].rstrip(".")
    ref = m.get("reference") or {}
    if ref.get("kind") == "measured" and ref.get("availability") != "available":
        return "Measured data not yet released"
    return "Inputs being prepared"


# ── case pages ──────────────────────────────────────────────────────────────


_PROOFS: tuple[dict, dict] | None = None


def proofs() -> tuple[dict, dict]:
    """(registry, short id -> entry) for the FloodLean proofs; entries only while its Tier A run passed."""
    global _PROOFS
    if _PROOFS is None:
        from benchmark1d2d.catalog import formal_proofs
        data = formal_proofs.load(H.ROOT) or {}
        _PROOFS = (data, formal_proofs.badges(data))
    return _PROOFS


PROOF_TITLE = ("The exact reference solution of this test is machine-checked in Lean 4 (FloodLean, L1, exact arithmetic). "
               "It is a statement about the reference, not about any model's result.")


def proof_tag(sid: str) -> str:
    e = proofs()[1].get(sid)
    if not e:
        return ""
    return (f'<a class="tag proved" href="{esc(e["url"])}" title="{esc(PROOF_TITLE)}">'
            f'Reference proved in Lean · {e["theorems"]} theorem{"s" if e["theorems"] != 1 else ""}</a>')


def proof_note(sid: str) -> str:
    """The paragraph under 'Reference' on a test page."""
    from benchmark1d2d.catalog import formal_proofs
    data, by = proofs()
    e = by.get(sid)
    if not e:
        return ""
    fl = data["floodlean"]
    shared = (f" The same {e['theorems']} theorems cover {esc(', '.join(e['shared_with']))}." if e.get("shared_with") else "")
    return (f'<p class="callout proved"><b>Reference proved (L1, exact arithmetic).</b> '
            f'{e["theorems"]} Lean 4 theorems ({esc(e["labels"])}) in <a href="{esc(e["url"])}">FloodLean <code>{esc(e["module"])}</code></a> '
            f'show that {esc(e["proves"])}.{shared} '
            f'They were checked by FloodLean\'s <a href="{esc(fl["tier_a"]["job_url"])}">Tier A verification run</a> at commit '
            f'<code>{esc(fl["commit"][:12])}</code>. This is about the reference solution only: it says nothing about any model\'s result. '
            f'<a href="{esc(formal_proofs.statements_url(data))}">All statements</a> · '
            f'<a href="{esc(formal_proofs.limits_url(data))}">what is not proved</a>.</p>')


def _tags(m: dict) -> str:
    kind = (m.get("reference") or {}).get("kind")
    first = {"analytic": ("Exact answer known", "blue"), "measured": ("Measured in a lab or the field", "blue"),
             "intercomparison": ("Benchmark with known end states", "blue"),
             "exact_states": ("Exact answer known", "blue"), "pinned_engine": ("Compared with a pinned engine", "blue")}.get(kind, (kind, ""))
    dim = m["physics"]["dimensionality"]
    flow = m["physics"]["flow_type"].replace("_", " ")
    status = {"frozen": "Frozen: inputs and answer fixed", "candidate": "Candidate", "draft": "Draft: needs data"}.get(m["status"], m["status"])
    return (f'<span class="tag {first[1]}">{esc(first[0])}</span><span class="tag">{esc(dim)} · {esc(flow)}</span>'
            f'<span class="tag">{esc(status)}</span>{proof_tag(sid_of(m["test_id"]))}')


def _source_short(m: dict) -> str:
    cites = m["provenance"].get("citations") or []
    if not cites:
        return ""
    c = cites[0]
    a = (c.get("authors") or ["?"])[0].split(",")[0]
    return f"{a} ({c.get('year', 'n.d.')})"


def compare_chart(m: dict, runs: dict, exact: dict | None, profiles: dict) -> tuple[str, str]:
    """The interactive chart (exact answer + model curves, optional replay). Returns (html, data script)."""
    from profiles import CHART

    sid = sid_of(m["test_id"])
    spec = CHART.get(sid)
    if spec is None or (exact is None and not profiles):
        return "", ""
    series = []
    keys = [k for k in SOLVERS_ORDER(set(profiles)) if k in profiles]
    for k in keys:
        s = SOLVER[k]
        series.append(dict(key=k, label=series_label(k, keys), color=s["color"], x=profiles[k]["x"], y=profiles[k]["y"],
                           dots=s["kind"] == "suite", dx=profiles[k].get("dx"), hidden=far_off(m, runs.get(k))))
    fronts = {}
    for k, c in runs.items():
        for r in c.get("criteria_results", []):
            if r.get("metric") == "volume_front_error" and r.get("observed") is not None:
                fronts[k] = round(r["observed"], 1)
    front_exact = None
    if sid == "A1F-010":
        from references.ritter import volume_front_position

        prm = m["reference"]["generator"]["parameters"]
        front_exact = volume_front_position(float(m["simulation"]["t_end"]), 0.05, h0=prm["h0"], x0=prm["x0"], g=prm["g"])
    data = dict(sid=sid, xlabel=spec["x"], ylabel=spec["y"], exact=exact, series=series, fronts=fronts, rescale=True,
                front=sid == "A1F-010" and bool(fronts), front_exact=front_exact, dam=(1000 if sid == "A1F-010" else 0 if sid == "A1F-011" else None))
    front_limit = next((float(c["threshold"]["value"]) for c in m["scoring"]["criteria"] if c.get("metric") == "volume_front_error"), None)
    data["front_limit"] = front_limit
    on_btns = '<button type="button" class="pill" data-series="exact" aria-pressed="true"><span class="sw" style="background:var(--water)"></span>Exact answer</button>' if exact else ""
    off_btns = ""
    for s in series:
        sw = f'<span class="sw dot" style="color:{s["color"]}"></span>' if s["dots"] else f'<span class="sw" style="background:{s["color"]}"></span>'
        on = not ((s["key"] == "lisflood-acc" and len(series) > 1) or s.get("hidden"))
        b = f'<button type="button" class="pill" data-series="{s["key"]}" aria-pressed="{"true" if on else "false"}">{sw}{esc(s["label"])}</button>'
        if on:
            on_btns += b
        else:
            off_btns += b
    hid = [x["label"] for x in series if x.get("hidden")]
    n_off = off_btns.count("<button")

    def series_key(label: str) -> str:
        """The legend under a chart: the curves drawn now, then the rest folded away (the test leads, not the models)."""
        more = ""
        if n_off:
            why = " Some are hidden because they are far off the exact answer." if hid else ""
            more = (f'<details class="more-series"><summary>Show {n_off} more model{"s" if n_off != 1 else ""}</summary>'
                    f'<p class="small muted">Select a name to draw it.{why}</p>'
                    f'<div class="toggles" role="group" aria-label="More models">{off_btns}</div></details>')
        return f'<div class="series-key"><div class="toggles" role="group" aria-label="{label}">{on_btns}</div>{more}</div>'

    replay = bool(exact and exact.get("frames"))
    t_end = float(m["simulation"]["t_end"])
    controls = ""
    if replay:
        controls = f"""<div class="controls">
  <button type="button" class="play" aria-label="Play"><svg viewBox="0 0 18 18" aria-hidden="true"><path d="M4 2 L16 9 L4 16 Z"/></svg></button>
  <label>Time since the start<input type="range" class="scrub" min="0" max="{len(exact['times']) - 1}" step="1" value="{len(exact['times']) - 1}"></label>
  <div class="readout">Press play, or drag the slider, to watch the exact answer unfold. Models are compared at the end, t = {nice(t_end, 3)} s.</div>
</div>"""
    elif series:
        controls = '<div class="controls"><div class="readout"></div></div>'
    html_ = f"""<section class="replay" aria-label="Exact answer and model results">
  <div class="replay-top"><h3 class="h3">{"The exact answer, with the models drawn on it" if exact else "The models"}</h3><div class="tlabel" aria-live="polite"></div></div>
  <svg class="chart" viewBox="0 0 1000 380" role="img" aria-label="{esc(spec['y'])} against {esc(spec['x'].lower())}: exact answer and model results"></svg>
  {controls}
  {series_key("Show on the chart")}
  {_data_script(data)}
</section>"""
    if front_exact is not None and fronts:
        # a close-up of the front: lags of a few metres are invisible on the whole channel
        ex_final = ({k: v for k, v in exact.items() if k not in ("frames", "times")} if exact else None)
        if ex_final and exact.get("frames"):
            ex_final["y"] = exact["frames"][-1]
        lo = front_exact - 4 * (front_limit or 10)
        close = dict(data, exact=ex_final, rescale=False, dam=None, front=True, front_marks=True,
                     xlim=[lo, front_exact + 3 * (front_limit or 10) + 40], ylim=[0, 0.16])
        html_ += f"""<details class="fold"><summary>Close-up of the flood front</summary><section class="replay" aria-label="Close-up of the flood front">
  <p class="small muted" style="margin:0 0 8px">The last stretch of the flood, 15 times taller. The dashed line is the exact front (where the last 5 % of the released water begins), the shaded band the {nice(front_limit or 0, 2)} m allowed, and each triangle a model's front.</p>
  <svg class="chart" viewBox="0 0 1000 380" role="img" aria-label="Close-up of the flood front: exact answer and model results"></svg>
  <div class="controls"><div class="readout"></div></div>
  {series_key("Show on the close-up")}
  {_data_script(close)}
</section></details>"""
    return html_, ""


BUILD_COMMIT = ""   # set by build.py: the commit the site was built from
INPUT_ZIPS: dict = {}  # (sid, key) -> (published path, bytes), set by build.py
SETUP_BASES: set = set()  # model keys the suite can re-run with a proposed set-up (benchmark1d2d.setups), set by build.py


OUTPUT_ZIPS: dict = {}  # (sid, key) -> {"url", "bytes", "sha256", "date"}: what the solver wrote, as release files (set by build.py)


def _kb(n: int) -> str:
    return f"{nice(n / 1e6, 2)} MB" if n >= 1e6 else f"{nice(n / 1024, 2)} KB"


def _value_for(value, sid: str) -> str:
    """A setting's value on one test, from a per-test list such as "0.001 (A1F-001, A1F-010); 0.01 (A1D-001)"."""
    import re as _re

    text = str(value)
    for val, tests in _re.findall(r"([^;()]+?)\s*\(([^)]*)\)", text):
        if sid in [t.strip() for t in tests.split(",")]:
            return val.strip()
    return text


def settings_rows(key: str, sid: str) -> str:
    """The settings changed from the engine's default that apply to this test, as table rows."""
    rec = CONFIG.get(key) or {}
    rows = []
    for ch in rec.get("changed_from_default", []):
        if ch.get("cases") and sid not in ch["cases"]:
            continue
        why = ("Required by the case. " if ch.get("required_by_case") else "Selects the method tested. " if ch.get("selects_method") else "") + ch.get("reason", "")
        rows.append(f'<tr><td><code>{esc(ch["setting"])}</code></td><td>{esc(_value_for(ch["value"], sid))}</td>'
                    f'<td>{esc("" if ch.get("default") is None else ch["default"])}</td><td>{esc(why)}</td></tr>')
    return "".join(rows)


def run_block(sid: str, k: str, card: dict, up: str = "../") -> str:
    """Everything needed to check this result: the settings, the files the solver read and wrote, the score card, and how to re-run it."""
    import recipes

    r = recipes.recipe(k, sid) if SOLVER.get(k, {}).get("kind") not in ("submitted",) else None
    base = SOLVER.get(k, {}).get("base")
    if r is None and base:  # a proposed set-up: the base model's runner, with the set-up file
        r = recipes.recipe(base, sid)
        if r:
            slug = k.removeprefix("setup-")
            r = {**r, "run": [f"BENCH_SETUP=setups/{slug}/setup.json " + line for line in r["run"]]}
    rec = CONFIG.get(k) or {}
    prov = provenance(k, card)
    ver = (card.get("solver") or {}).get("version") or ""
    commit = BUILD_COMMIT[:12] or "master"
    z = INPUT_ZIPS.get((sid, k))
    o = OUTPUT_ZIPS.get((sid, k))
    rows = settings_rows(k, sid)
    tier = rec.get("tier")
    submitted = prov in ("owner", "submitted_files", "submitted")
    if submitted:
        opts = ((card.get("solver") or {}).get("adapter") or "").split("; ", 1)
        said = opts[1].removeprefix("options: ").removeprefix("settings: ") if len(opts) > 1 else ""
        settings = (f'<li><b>Settings.</b> {tier_badge(k)} As the submitter describes them: {esc(said) if said else "<span class=muted>not described</span>"}.'
                    f'{" The model files below hold the full set-up." if z else ""}</li>')
    else:
        settings = (f'<li><b>Settings.</b> {tier_badge(k)} '
                    + (f'Changed from the engine\'s default for this test:</li></ul><div class="table-scroll"><table class="data small-table"><thead><tr><th>Setting</th><th>Value</th><th>Default</th><th>Why</th></tr></thead><tbody>{rows}</tbody></table></div><ul class="check-list">'
                       if rows else "Every setting is the engine's own default, apart from what the test itself defines (geometry, boundaries, friction, grid).</li>")
                    + f'<li class="small muted">{esc(config_records.AUDIT.get(rec.get("defaults_audit", ""), ""))} '
                      f'<a href="{BLOB}configurations/{esc(k)}.json">Full configuration record (.json)</a> · <a href="{up}solvers/{esc(k)}.html#setup">how this model is set up on every test</a></li>') if rec else ""
    if submitted:
        inputs = (f'<li><b>Model files.</b> <a href="{up}{esc(z[0])}" download>Model files (.zip, {_kb(z[1])})</a>: what the submitter\'s software read (<code>model/</code>) and wrote (<code>output/</code>), with their SHA-256.</li>'
                  if z else '<li><b>Model files.</b> <span class="muted">None were sent with these results, so they cannot be checked from here.</span></li>')
    else:
        inputs = (f'<li><b>What the solver read.</b> <a href="{up}{esc(z[0])}" download>Model files (.zip, {_kb(z[1])})</a>: the exact input files, one folder per grid where the test has several, with their SHA-256.</li>'
                  if z else '<li><b>What the solver read.</b> <span class="muted">The model files are published with this model\'s next run.</span></li>')
    outputs = "" if submitted and not o else (f'<li><b>What the solver wrote.</b> <a href="{esc(o["url"])}" download>Output files (.zip, {_kb(o["bytes"])})</a>: its own output files as written, and the results file the scorer read{(", from the run of " + esc(o["date"])) if o.get("date") else ""}.</li>'
               if o else '<li><b>What the solver wrote.</b> <span class="muted">The output files are published with this model\'s next run.</span></li>')
    sc = (f'<li><b>The score card.</b> <a href="{up}data/scorecards/{esc(k)}/{esc(card["_path"].name)}" download>{esc(card["_path"].name)}</a>, signed; check it with <code>benchmark1d2d verify-card</code>. '
          f'The test itself (inputs, exact answer, checks): <a href="{up}data/cases/{esc(sid)}.zip" download>{esc(sid)}.zip</a>.</li>') if card.get("_path") else ""
    rerun = ""
    if r:
        steps = "\n".join([f"git clone {recipes.REPO_URL} && cd benchmark1d2d", f"git checkout {commit}"] + r["install"] + r["run"])
        rerun = (f'<p class="small"><b>Run it again.</b> {esc(card.get("solver", {}).get("name", ""))}{f" · version {esc(ver)}" if ver and ver not in card.get("solver", {}).get("name", "") else ""} · '
                 f'runs on {esc(r["platform"])} · produced by <a href="{REPO_URL}/blob/master/{esc(r["script"])}">{esc(r["script"])}</a> '
                 f'in <a href="{REPO_URL}/blob/master/.github/workflows/{esc(r["workflow"])}">{esc(r["workflow"])}</a>.</p>'
                 f'<pre class="code"><code>{esc(steps)}</code></pre>' + (f'<p class="small">{esc(r["note"])}</p>' if r.get("note") else ""))
    propose = (f'<p class="small propose"><b>Know this software well?</b> If a different set-up would do better, '
               f'<a href="{up}setups.html#propose">propose it</a>: the suite re-runs it and shows it beside this result under your name.</p>'
               if k in SETUP_BASES else
               f'<p class="small propose"><b>Know this software well?</b> If a different set-up would do better, run it yourself and '
               f'<a href="{up}score.html#{esc(sid)}">publish the result with your model files</a>; it is shown beside this one under your name.</p>')
    if prov in ("owner", "submitted_files", "submitted"):
        propose = ('<p class="small propose"><b>Know this software well?</b> Run the test with a different set-up and '
                   f'<a href="{up}score.html#{esc(sid)}">publish it with your model files</a>; it is shown beside this one under your name.</p>')
    who = f'<p class="small">{provenance_chip(k, card)} {esc(PROVENANCE[prov][1])}</p>'
    return (f'<details class="share run-it check-it" open><summary>Check this result</summary>{who}'
            f'<p class="small">Everything someone who knows {esc(SOLVER[k]["name"])} needs to judge whether it was set up well, and to try a better set-up.</p>'
            f'<ul class="check-list">{settings}{inputs}{outputs}{sc}</ul>{rerun}{propose}</details>')



def share_block(sid: str, k: str, card: dict) -> str:
    """A link to this result and a badge to embed it."""
    link = f"{SITE_URL}results.html#cell={sid}|{k}"
    badge = f"{SITE_URL}badges/{sid}/{k}.svg"
    word = measures.label(measures.score(card))
    md = f"[![Benchmark1D2D {sid}: {word}]({badge})]({link})"
    html_ = f'<a href="{link}"><img src="{badge}" alt="Benchmark1D2D {sid}: {word}"></a>'
    return (f'<details class="share"><summary>Share or embed this result</summary>'
            f'<p class="small"><img src="../badges/{esc(sid)}/{esc(k)}.svg" alt="" height="20"></p>'
            f'<label class="small">Link<input type="text" readonly value="{esc(link)}" onclick="this.select()"></label>'
            f'<label class="small">Badge (Markdown)<input type="text" readonly value="{esc(md)}" onclick="this.select()"></label>'
            f'<label class="small">Badge (HTML)<input type="text" readonly value="{esc(html_)}" onclick="this.select()"></label>'
            f'<p class="small muted">The badge always shows the latest published result.</p></details>')


def series_label(k: str, keys: list[str]) -> str:
    """A model's name on a chart, with its variant when another series has the same name."""
    s_ = SOLVER[k]
    same = sum(1 for o in keys if SOLVER[o]["name"] == s_["name"])
    if same < 2:
        return s_["name"]
    sub = s_["sub"].split("·")[-1].strip()
    return f'{s_["name"]} {sub}'


def far_off(m: dict, card: dict | None) -> bool:
    """A run that fails its first gating check by more than three times the limit starts hidden on the chart."""
    if not card or card.get("passed"):
        return False
    for r in card.get("criteria_results", []):
        if r.get("gating") and r.get("observed") is not None and r["threshold"]["op"] == "abs<=":
            return abs(r["observed"]) > 3 * float(r["threshold"]["value"])
    return False


def _data_script(data: Any) -> str:
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/json" class="chart-data">{text}</script>'


def network_charts(m: dict, runs: dict, charts: list | None) -> str:
    """Extra charts (drainage, coupled and flood-gauge tests, site/netcharts.py), one section each."""
    out = []
    for ch in charts or []:
        series = []
        keys = SOLVERS_ORDER(set(ch["series"]) & set(runs))
        for k in keys:
            s_ = SOLVER[k]
            d = ch["series"][k]
            series.append(dict(key=k, label=series_label(k, keys), color=s_["color"],
                               x=d["x"], y=d["y"], dots=bool(d.get("dots")), join=bool(d.get("dots"))))
        if not series:
            continue
        ex = ch.get("exact")
        data = dict(xlabel=ch["xlabel"], ylabel=ch["ylabel"], exact=ex, series=series, band=ch.get("band"), symmetric=ch.get("symmetric", False),
                    rescale=ch.get("rescale", False), snap=ch.get("snap", False), unit=ch.get("unit", ""), labels=ch.get("labels"),
                    free=ch.get("free", False))
        toggles = (f'<button type="button" class="pill" data-series="exact" aria-pressed="true"><span class="sw" style="background:var(--water)"></span>{esc(ex.get("label") or "Exact answer")}</button>'
                   if ex else "")
        for s_ in series:
            toggles += f'<button type="button" class="pill" data-series="{s_["key"]}" aria-pressed="true"><span class="sw" style="background:{s_["color"]}"></span>{esc(s_["label"])}</button>'
        out.append(f"""<section class="replay" aria-label="{esc(ch['title'])}">
  <h3>{esc(ch['title'])}</h3>
  {f'<p class="chart-note">{esc(ch["note"])}</p>' if ch.get("note") else ''}
  <svg class="chart" viewBox="0 0 1000 380" role="img" aria-label="{esc(ch['title'])}: {esc(ch['ylabel'])} against {esc(ch['xlabel'].lower())}"></svg>
  <div class="controls"><div class="readout">Point at the chart to read every model's value; select a name to hide or show it.</div></div>
  <div class="series-key"><div class="toggles" role="group" aria-label="Show on the chart">{toggles}</div></div>
  {_data_script(data)}
</section>""")
    return "".join(out)


def conv_chart(m: dict, runs: dict) -> str:
    """Server-drawn log–log chart of error against grid size, one line per model."""
    pts = []
    for k in SOLVERS_ORDER(set(runs)):
        c = (runs[k].get("convergence_result") or {})
        if c.get("errors") and c.get("spacings") and all(e > 0 for e in c["errors"]):
            pts.append((k, c["spacings"], c["errors"], c.get("observed_order")))
    if not pts:
        return ""
    allx = [x for _, xs, _, _ in pts for x in xs]
    ally = [y for _, _, ys, _ in pts for y in ys]
    x0, x1 = math.log10(min(allx)) - 0.08, math.log10(max(allx)) + 0.08
    y0, y1 = math.log10(min(ally)) - 0.15, math.log10(max(ally)) + 0.15
    W, Hh, L, R, T, B = 560, 300, 74, 20, 16, 44
    px = lambda v: L + (math.log10(v) - x0) / (x1 - x0) * (W - L - R)  # noqa: E731
    py = lambda v: T + (y1 - math.log10(v)) / (y1 - y0) * (Hh - T - B)  # noqa: E731
    units = "m" if m["scoring"]["convergence"].get("variable") in ("h",) else ""
    out = []
    for e in range(int(math.floor(y0)), int(math.ceil(y1)) + 1):
        for mult in (1, 3):
            v = mult * 10 ** e
            if y0 <= math.log10(v) <= y1:
                lab = length(v) if units == "m" else nice(v)
                out.append(f'<line x1="{L}" x2="{W - R}" y1="{py(v):.1f}" y2="{py(v):.1f}" stroke="var(--rule-2)"/>'
                           f'<text x="{L - 8}" y="{py(v) + 4:.1f}" text-anchor="end" font-size="12" fill="var(--ink-2)">{lab}</text>')
    for v in sorted(set(allx)):
        out.append(f'<text x="{px(v):.1f}" y="{Hh - 22}" text-anchor="middle" font-size="12" fill="var(--ink-2)">{nice(v, 3)}</text>')
    out.append(f'<text x="{(L + W - R) / 2}" y="{Hh - 4}" text-anchor="middle" font-size="12" fill="var(--ink-2)">grid cell size</text>')
    legend = []
    for k, xs, ys, p in pts:
        s = SOLVER[k]
        col = s["color"]
        d = " ".join(f'{"M" if i == 0 else "L"}{px(x):.1f},{py(y):.1f}' for i, (x, y) in enumerate(zip(xs, ys)))
        out.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2.5"><title>{esc(s["name"])} {esc(s["sub"])}: rate {nice(p, 2) if p is not None else "n/a"}</title></path>')
        for x, y in zip(xs, ys):
            fill = "var(--sheet)" if s["kind"] == "suite" else col
            out.append(f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="4" fill="{fill}" stroke="{col}" stroke-width="2"/>')
        name = s["name"] if not k.startswith("lisflood") else f'{s["name"]} {s["sub"].split("·")[-1].strip()}'
        if s["kind"] == "setup":
            name = f'{s["name"]} · {s["sub"]}'
        legend.append(f'<span><span class="sw" style="background:{col};width:14px;height:4px"></span>{esc(name)} · rate {nice(p, 2) if p is not None else "n/a"}</span>')
    svg = f'<svg viewBox="0 0 {W} {Hh}" role="img" aria-label="Average error against grid size for each model, on log scales" style="width:100%;height:auto;display:block">{"".join(out)}</svg>'
    return svg + f'<div class="keyrow">{"".join(legend)}</div>'


COUPLEDVIEW: set = set()  # tests the 1D/2D viewer can replay (site/coupledview.py), set by the build
NETVIEW: dict[str, dict] = {}  # sid -> the network viewer's entry (site/netresults.py), set by the build


def model_file_card(m: dict) -> str:
    """The SWMM or EPANET input file, up front: download it, or open it on the map."""
    sid = sid_of(m["test_id"])
    nv = NETVIEW.get(sid)
    if not nv:
        return ""
    engine = "EPA SWMM 5" if nv["kind"] == "swmm" else "EPANET 2"
    if sid.startswith("B-"):
        what = f"Every engine runs this {engine} input file unchanged. Open it in {engine}, or in any engine that reads the format, and you are running exactly what was scored."
    elif sid == "A1F-100":
        what = (f"The published Bellinge model with the dates of the 29 June 2012 storm set, as the suite ran it. It reads the rain-gauge file "
                f"that comes with the model from DTU Data; the other seven storms differ only in their dates.")
    else:
        what = (f"The suite writes this {engine} input file from the test's inputs. Each engine's own copy, as it ran, is in "
                f"<em>Run it yourself</em> under its result below.")
    return f"""<section class="section" style="padding-bottom:0"><div class="card nv-file-card">
  <div class="nv-file-card-text">
    <h2>The model file</h2>
    <p>{what}</p>
    <div class="btns">
      <a class="btn primary" href="../{esc(nv['inp'])}" download>Download {esc(nv['inp_name'])} <span class="nv-kb">{(f"{nv['bytes'] / 1048576:.1f} MB") if nv['bytes'] >= 1048576 else f"{max(1, round(nv['bytes'] / 1024))} KB"}</span></a>
      <a class="btn ghost" href="#see">Open it on the map</a>
    </div>
    <p class="small muted" style="margin-top:12px">On the map: click any element to see its line in the file and every engine's result there over time{", or colour the network by how far each engine is from the reference" if sid.startswith("B-") else ""}.</p>
  </div>
  {f'<a class="nv-thumb-link" href="#see" aria-label="Open the network on the map">{nv["thumb"]}</a>' if nv.get("thumb") else ""}
</div></section>"""


def _check_value(ck: dict) -> str:
    """A check's value; the error on each grid as a short list, one grid per line."""
    if ck.get("kind") == "grid":
        return '<ul class="grid-err">' + "".join(f"<li>{esc(part)}</li>" for part in str(ck["value"]).split(" · ")) + "</ul>"
    return esc(ck["value"])


CONV_WORDS = {"pass": "yes", "fail": "too slowly", "inconclusive": "not clear yet", "at_floor": "limited by number precision"}


def _conv_cell(c: dict) -> str:
    """How fast this run's error shrinks on finer grids, with the same plain verdict as the convergence chart."""
    cv = (c.get("_judged") or {}).get("converges") or {}
    order = cv.get("order", (c.get("convergence_result") or {}).get("observed_order"))
    if order is None:
        return '<td class="num">–</td>'
    word = CONV_WORDS.get(cv.get("verdict"), "")
    if cv.get("verdict") == "fail" and order < 0.1:
        word = "no, the error does not shrink"
    return f'<td class="num">{esc(nice(order, 2))}</td><td>{esc(word)}</td>'


def setup_spec(m: dict) -> dict | None:
    """The test's SETUP.md (what to build, in plain words), split into its lead and its sections."""
    f = m["_case_dir"] / "SETUP.md"
    if not f.is_file():
        return None
    text = f.read_text(encoding="utf-8")
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    lead, sections, cur = [], [], None
    for ln in lines:
        if ln.startswith("## "):
            cur = [ln[3:].strip(), []]
            sections.append(cur)
        elif cur is None:
            lead.append(ln)
        else:
            cur[1].append(ln)
    words = {"Build": "Build", "Start": "Starting state", "Boundaries": "Boundaries", "Run": "Run and report"}
    return {"lead": H.md("\n".join(lead).strip(), source=f) if "".join(lead).strip() else "",
            "sections": [(words.get(t, t), H.md("\n".join(b).strip(), source=f)) for t, b in sections if "".join(b).strip()]}


def test_section(m: dict, sid: str, st: dict, result_line: str = "") -> str:
    """The test itself, first on the page: its sketch, what it is, why it matters, how to set it up, what is checked and against what.

    ``result_line`` is a one-line pointer to the results further down: they are the second note, the test is the first."""
    spec = setup_spec(m)
    kind = (m.get("reference") or {}).get("kind")
    truth = {"analytic": "An exact mathematical solution", "exact_states": "Exact end states, from conservation of water",
             "intercomparison": "Known end states that follow from the inputs", "measured": "Laboratory or field measurements",
             "pinned_engine": "The same file run in a pinned reference engine"}.get(kind, "")
    src = _source_short(m)
    levels = (m["simulation"].get("mesh_refinement") or {}).get("levels") or []
    grid = (f"Run on {len(levels)} grids, {nice(max(levels), 3)} m down to {nice(min(levels), 3)} m; the checks are scored on the finest, "
            "and the error should shrink as the grid gets finer." if len(levels) > 1 else "")
    must = "".join(f"<li>{esc(x)}</li>" for x in st["must"])
    if spec:
        steps = "".join(f'<div class="td-step"><h4>{esc(t)}</h4><div class="prose">{b}</div></div>' for t, b in spec["sections"])
        build = (f'<h3>How to set it up</h3>{steps}'
                 f'<p class="small muted">Everything named here is in the test download, with the exact answer and the scoring.</p>')
        lead = spec["lead"] or f"<p>{esc(st['what'])}</p>"
    else:
        build = (f'<h3>How to set it up</h3><p>The full specification is in the <a href="{TREE}{esc(m["_rel"])}">test files</a>. '
                 f'This test is still a draft, so its plain-language set-up has not been written yet.</p>')
        lead = f"<p>{esc(st['what'])}</p>"
    links = [f'<a class="btn primary sm" href="../data/cases/{sid}.zip" download>Download the test (.zip)</a>']
    if (H.DIST / "data" / "check" / f"{sid}.json").exists():
        links.append(f'<a class="btn ghost sm" href="../score.html#{sid}">Check your own results</a>')
    return f"""<section class="section test-def" id="test">
  <h2>The test</h2>
  <div class="td-grid">
    <div class="td-main">
      <div class="td-intro">
        <figure class="td-fig">{tile_svg(sid, "Sketch of the test: " + st["name"], fit="meet")}<figcaption>Sketch, not to scale.</figcaption></figure>
        <div><div class="td-lead">{lead}</div>
        {f'<p class="td-why"><b>Why it matters.</b> {esc(st["why"])}</p>' if st.get("why") else ''}</div>
      </div>
      {build}
    </div>
    <aside class="td-side">
      <h3>A model passes if it can</h3><ul class="td-must">{must}</ul>
      {f'<p class="small muted">{esc(grid)}</p>' if grid else ''}
      <h3>Compared with</h3><p>{esc(truth)}{(", " + esc(src)) if src else ""}</p>
      {f'<h3>Results</h3><p>{result_line}</p>' if result_line else ''}
      <div class="btns">{"".join(links)}</div>
    </aside>
  </div>
</section>"""


TIER_SHORT = {"T0": "Defaults", "T1": "Developer's guidance", "T2": "Expert set-up"}
TIER_GROUP = {"T0": ("Out of the box", "Each engine's own defaults, plus only what the test defines."),
              "T1": ("Following the developer's guidance", "Changes the developer's own published guidance recommends for this kind of flow."),
              "T2": ("Expert set-ups", "Settings chosen by someone who knows the software: the maintainers or anyone who proposes one. Shown beside the defaults, never in their place.")}


def result_detail(m: dict, sid: str, k: str, card: dict) -> str:
    """One model's result, opened: how it was modelled, its checks, and the files to check it."""
    import approach as _ap
    import recipes

    s = SOLVER[k]
    how = _ap.approach(k if s["kind"] != "setup" else s.get("base"), sid)
    extra = ""
    st_ = (card.get("solver") or {}).get("setup")
    if st_:
        ch = ", ".join(f"{c['setting']} {c['value']}" + (f" (was {c['was']})" if c.get("was") else "") for c in st_.get("changes", []))
        f_ = H.ROOT / "setups" / st_["slug"] / "setup.json"
        reason = json.loads(f_.read_text(encoding="utf-8")).get("reason", "") if f_.is_file() else ""
        extra = (f'<p><b>What the set-up changes.</b> {esc(ch)}.{(" " + esc(reason)) if reason else ""} '
                 f'<span class="muted">Proposed by {esc(st_["proposed_by"])}.</span></p>')
    else:
        rows = settings_rows(k, sid)
        if rows:
            extra = (f'<details class="rd-settings"><summary>Settings changed from the engine\'s defaults</summary><div class="table-scroll"><table class="data small-table">'
                     f'<thead><tr><th>Setting</th><th>Value</th><th>Default</th><th>Why</th></tr></thead><tbody>{rows}</tbody></table></div></details>')
    if not how and s["kind"] == "submitted":
        how = "Run and set up by the submitter. " + esc(((card.get("solver") or {}).get("adapter") or "").split("; ", 1)[-1])
    checks = "".join(
        f'<tr class="{"" if ck["gating"] else "rd-info"}"><td>{esc(ck["label"])}</td><td>{_check_value(ck)}</td><td class="muted">{esc(ck["limit"])}</td></tr>'
        for ck in checks_for(m, card))
    note = NOTES.get((sid, k), "")
    flag = engine_line(card) if ((card.get("run") or {}).get("engine") or {}).get("flagged") else ""
    # the files to check it, on one line
    z, o = INPUT_ZIPS.get((sid, k)), OUTPUT_ZIPS.get((sid, k))
    files = []
    if z:
        files.append(f'<a href="../{esc(z[0])}" download>Model files</a> <span class="muted">({_kb(z[1])})</span>')
    if o:
        files.append(f'<a href="{esc(o["url"])}" download>Output files</a> <span class="muted">({_kb(o["bytes"])})</span>')
    if card.get("_path"):
        files.append(f'<a href="../data/scorecards/{esc(k)}/{esc(card["_path"].name)}" download>Signed score card</a>')
    rec = CONFIG.get(k)
    if rec:
        files.append(f'<a href="../solvers/{esc(k)}.html#setup">Model page</a>')
    r = recipes.recipe(k, sid) if s["kind"] not in ("submitted",) else None
    if r is None and s.get("base"):
        r = recipes.recipe(s["base"], sid)
        if r:
            r = {**r, "run": [f"BENCH_SETUP=setups/{k.removeprefix('setup-')}/setup.json " + line for line in r["run"]]}
    rerun = ""
    if r:
        steps = "\n".join([f"git clone {recipes.REPO_URL} && cd benchmark1d2d", f"git checkout {BUILD_COMMIT[:12] or 'master'}"] + r["install"] + r["run"])
        rerun = (f'<details class="rd-rerun"><summary>Run it yourself</summary><p class="small">Runs on {esc(r["platform"])}, with '
                 f'<a href="{REPO_URL}/blob/master/{esc(r["script"])}">{esc(r["script"])}</a>.</p><pre class="code"><code>{esc(steps)}</code></pre></details>')
    propose = (f'<a href="../setups.html#propose">Propose a better set-up</a>' if k in SETUP_BASES or s.get("base") in SETUP_BASES
               else f'<a href="../score.html#{esc(sid)}">Submit a better set-up</a>')
    rt = (card.get("run") or {}).get("wall_seconds")
    run_txt = (f'{esc(measures.fmt_time(rt))} on the finest grid · {esc(machine_info.summary((card.get("run") or {}).get("machine")))} · '
               if rt is not None else "")
    return f"""<div class="rd">
    <div class="rd-how"><h4>How it was modelled</h4><p>{esc(how) if how else '<span class="muted">Not described.</span>'}</p>{extra}</div>
    <div class="rd-checks"><h4>Checks</h4><div class="table-scroll"><table class="rd-table"><thead><tr><th>Check</th><th>Result</th><th>Against the limit</th></tr></thead><tbody>{checks}</tbody></table></div>
    {flag}{f'<p class="note small">{esc(plain_note(note))}</p>' if note else ''}</div>
    <div class="rd-foot"><span class="small muted">{run_txt}{esc(PROVENANCE[provenance(k, card)][0])}</span>
      <span class="rd-links">{" · ".join(files + [propose])}</span></div>
    {rerun}
  </div>"""


def results_section(m: dict, sid: str, runs: dict, order: list[dict], not_yet: str, case_note: str | None) -> str:
    """Every model's result as one clean list, grouped by how it was set up; each row opens to how it was modelled and its checks."""
    if not order:
        return (f'<section class="section" id="models"><h2>Results</h2><p>No model has been scored on this test yet.</p>{not_yet}</section>')
    groups: dict[str, list[str]] = {}
    flags = {r["key"]: r.get("flag") for r in order}
    for r in order:
        groups.setdefault(tier_of(r["key"]) or "T0", []).append(r["key"])
    body = []
    n_more = sum(len(groups.get(t) or []) for t in ("T1", "T2"))
    for t in ("T0", "T1", "T2"):
        keys = groups.get(t) or []
        if not keys:
            continue
        title, what = TIER_GROUP[t]
        rows = []
        for k in keys:
            c, s = runs[k], SOLVER[k]
            sc = measures.score(c)
            wc = difference.worst_check(c)
            where = ""
            if wc is not None:
                d_ = {cc["id"]: cc for cc in m["scoring"]["criteria"]}.get(wc["id"], wc)
                where = check_label({**d_, "threshold": wc.get("threshold", d_.get("threshold", {}))})
            name = s["name"]
            sub = s["sub"]
            flag = ' <span class="rd-flag" title="The engine\'s own report flags this run">engine flag</span>' if flags.get(k) else ""
            rows.append(f"""<details class="rs-row" id="m-{esc(k)}">
  <summary><span class="rs-name"><span class="sw" style="background:{esc(s['color'])}"></span><b>{esc(name)}</b> <span class="rs-sub">{esc(sub)}</span>{flag}</span>
    <span class="rs-score">{score_pill(c)}</span><span class="rs-where">{esc(where)}</span>
    <span class="rs-time">{esc(measures.fmt_time((c.get("run") or {}).get("wall_seconds")))}</span><span class="rs-chev" aria-hidden="true"></span></summary>
  {result_detail(m, sid, k, c)}
</details>""")
        body.append(f'<div class="rs-group"><div class="rs-group-head"><h3>{esc(title)}</h3><p class="small muted">{esc(what)}</p></div>'
                    f'<div class="rs-list"><div class="rs-head" aria-hidden="true"><span>Model</span><span>Difference</span><span>Largest in</span><span>Run time</span><span></span></div>{"".join(rows)}</div></div>')
    if n_more and len(body) > 1:  # the defaults lead; tuned set-ups are one click away
        body = [body[0], f'<details class="fold rs-more"><summary>{n_more} more run{"s" if n_more != 1 else ""} with tuned set-ups</summary>{"".join(body[1:])}</details>']
    return f"""<section class="section" id="models">
  <div class="head-row"><h2 style="margin:0">Results</h2><div class="pf-tools"><button type="button" class="btn ghost sm" data-open-all="#models details.rs-row">Open all</button><button type="button" class="btn ghost sm" data-close-all="#models details.rs-row">Close all</button></div></div>
  <p class="muted">The difference is the largest error over the test's accuracy checks, as a percentage of the right answer. Select a model to see how it was built, each check, and the files to verify it.</p>
  {"".join(body)}
  {not_yet}
  {f'<p class="callout">{esc(case_note)}</p>' if case_note else ''}
  {sensitivity_html(sid)}
</section>"""


def case_page(m: dict, runs: dict, exact: dict | None, profiles: dict, legacy_figs: str, evidence: list[dict], extra: list | None = None,
              panels: dict | None = None) -> str:
    """One page per test: the interactive picture first, then every model's result, then the test itself.

    ``panels`` holds the interactive viewers that apply to this test, already pinned to it:
    ``maps`` (2D depth maps), ``conv`` (convergence chart), ``network`` (the network map), ``coupled`` (the 1D/2D replay)
    and ``scripts`` (the script tags they need).
    """
    panels = panels or {}
    from benchmark1d2d.catalog.promotion import checklist, next_stage

    sid = sid_of(m["test_id"])
    st = story(m)
    group = GROUPS.get(st["group"], "")
    chart_html, chart_data = compare_chart(m, runs, exact, profiles)
    net_html = network_charts(m, runs, extra)
    net_head = "Measurements and models" if (m.get("reference") or {}).get("kind") == "measured" else "Exact answer and models"
    netsec = (f'<section class="section" style="padding-bottom:0"><h2>{net_head}</h2>{net_html}</section>' if net_html else "")
    if net_html:
        chart_html = net_html

    figure = ("" if net_html else chart_html) or (f'<section class="card">{legacy_figs}</section>' if legacy_figs.strip() else "")
    order = ORDER(runs)
    order = [r for r in order if SOLVER[r["key"]]["kind"] != "suite"] + [r for r in order if SOLVER[r["key"]]["kind"] == "suite"]  # worked examples last
    levels = (m["simulation"].get("mesh_refinement") or {}).get("levels") or []
    grid_txt = (f"Each model runs the same inputs on {len(levels)} grids, from {nice(max(levels), 3)} m down to {nice(min(levels), 3)} m cells; the checks are scored on the {nice(min(levels), 3)} m grid, and each card lists the error on every grid."
                if len(levels) > 1 else "Each model runs the same inputs.")
    case_note = plain_note(CASE_NOTES.get(sid, "")) or None
    not_yet = ""
    if (sid.startswith("A1D") or sid.startswith("A12")) and m["status"] != "draft":
        nyl = NOT_YET_DRAINAGE if sid.startswith("A1D") else NOT_YET_COUPLED
        not_yet = (f'<div class="notyet"><div><b>Not run yet:</b> {esc(", ".join(nyl))}</div>'
                   f'<a href="../score.html#{sid}" style="font-weight:600">Run it and add yours</a></div>')
    elif m["track"] == "A" and m["physics"]["dimensionality"] in ("1D", "2D") and m["status"] != "draft":
        missing = [SOLVER[k]["name"] for k in PRODUCTION_2D if k not in runs and not k.startswith("lisflood-")]
        if not any(k.startswith("lisflood") for k in runs):
            missing.append("LISFLOOD-FP")
        missing = list(dict.fromkeys(missing)) + NOT_YET
        not_yet = (f'<div class="notyet"><div><b>Not run yet:</b> {esc(", ".join(missing))}</div>'
                   f'<a href="../score.html#{sid}" style="font-weight:600">Run it and add yours</a></div>')
    models = results_section(m, sid, runs, order, not_yet, case_note)
    # convergence + status
    conv = "" if panels.get("conv") else conv_chart(m, runs)
    cards_for = list(runs.values()) + list(evidence or [])
    items = checklist(m, cards_for)
    nxt = next_stage(m, cards_for)
    if m["status"] == "frozen":
        status_txt = "<b>Frozen.</b> Inputs, answer and checks are fixed; a change makes a new test version."
    elif nxt["next"]:
        need = [b["label"].lower() for b in nxt["blockers"]]
        status_txt = (f"<b>{esc(m['status'].capitalize())}.</b> " + (f"To become {esc(nxt['next'])} it needs: {esc('; '.join(need))}." if need else
                                                                         f"Ready to become {esc(nxt['next'])}, pending a maintainer's review."))
    else:
        status_txt = f"<b>{esc(m['status'].capitalize())}.</b>"
    downloads = [f'<a href="../data/cases/{sid}.zip" download>Download inputs (.zip)</a>']
    if (H.DIST / "data" / "check" / f"{sid}.json").exists():
        downloads.append(f'<a href="../score.html#{sid}">Check your results in the browser</a>')
    downloads.append(f'<a href="#details">Cite this test</a>')
    downloads.append(f'<a href="{TREE}{esc(m["_rel"])}">View on GitHub</a>')
    status_card = f"""<div class="card"><h2>Status of this test</h2><p>{status_txt}</p><div class="links-col">{''.join(downloads)}</div></div>"""
    split = (f'<section class="section split-row" style="padding-bottom:0"><div class="card"><h2>Error shrinks as the grid gets finer</h2>'
             f'<p class="small">Average error on each grid. A steeper line means the model converges faster.</p>{conv}</div>{status_card}</section>'
             if conv else f'<section class="section split-row" style="padding-bottom:0">{status_card}</section>')
    conv_live = panels.get("conv", "")
    # technical details
    kind = m["reference"]["kind"]
    ref_desc = {
        "analytic": f"Exact solution from <code>{esc(m['reference'].get('generator', {}).get('module', ''))}.{esc(m['reference'].get('generator', {}).get('function', ''))}</code>.",
        "intercomparison": "No exact or measured answer exists. The test is scored on states that follow from the inputs alone; published package results are context only.",
        "exact_states": "Exact states that follow from the inputs by conservation and hydrostatics: exchanged and discharged volumes, settled levels and steady flows, plus the model's own volume balance.",
        "measured": f"Measured data at <code>{esc(m['reference'].get('data_path', ''))}</code>; availability: <b>{esc(str(m['reference'].get('availability', 'unknown')).replace('_', ' '))}</b>.",
        "pinned_engine": f"{esc(m['reference'].get('engine'))} {esc(m['reference'].get('version'))}, run on the test's own input.",
    }.get(kind, "")
    states = ""
    if kind in ("intercomparison", "exact_states"):
        states = '<div class="table-scroll"><table class="data"><thead><tr><th>Expected state</th><th class=num>Value</th><th>Why it must hold</th></tr></thead><tbody>' + "".join(
            f"<tr><td><b>{esc(s['id'])}</b><div class=muted>{esc(s['variable'])}{(' at ' + esc(s.get('where') or s.get('element'))) if (s.get('where') or s.get('element')) else ''}</div></td>"
            f"<td class=num>{H.fmt(s['value'])} {esc(s['units'])}</td><td>{esc(s['derivation'])}</td></tr>"
            for s in m["reference"]["expected_states"]) + "</tbody></table></div>"
    pending = [e for e in m["inputs"] if e.get("pending")]
    missing = ""
    if pending or (kind == "measured" and m["reference"].get("availability") != "available"):
        items_ = "".join(f"<li><b>{esc(e['path'])}</b>: {esc(e['pending']['reason'])} <span class=muted>Source: {esc(e['pending'].get('obtain_from', ''))}</span></li>" for e in pending)
        if kind == "measured" and m["reference"].get("availability") != "available":
            items_ += f"<li><b>Reference data</b>: {esc(str(m['reference'].get('availability', '')).replace('_', ' '))}.</li>"
        missing = f'<div class="callout warn"><h2>What this test still needs</h2><ul>{items_}</ul></div>'
    readme = m["_case_dir"] / "README.md"
    readme_html = H.md(readme.read_text(encoding="utf-8"), source=readme) if readme.is_file() else ""
    notes = m["provenance"].get("adaptation_notes", "")
    readme_html = H._dedupe_paragraphs(readme_html, [m.get("description", ""), notes]).strip()
    cites = "".join(f"<li>{H.citation_text(c)}</li>" for c in m["provenance"]["citations"])
    xb = ""
    rb = [c for c in (evidence or []) if "official" in str(c.get("solver", {}).get("name", ""))]
    if rb:
        c = rb[0]
        worst = "; ".join(f"{check_label(r)} {with_units(abs(r['observed']), r['threshold']['units'])}" for r in c["criteria_results"] if r.get("observed") is not None)
        xb = (f'<p class="callout{"" if c["passed"] else " warn"}"><b>Second build of the reference.</b> The official EPA {esc(c["solver"]["name"].replace("EPA ", ""))} binaries, '
              f'run on this input and scored against the reference: {"pass" if c["passed"] else "fail"} ({esc(worst)}). '
              + ("Both builds agree, so the reference does not depend on the compiler." if c["passed"] else
                 "The two builds of the same version disagree beyond this test's limits.") + "</p>")
    legacy = f'<h3>More figures</h3><div class="figs-legacy">{legacy_figs}</div>' if (chart_html and legacy_figs.strip()) else ""
    tech = f"""<details class="tech" id="details">
  <summary>Technical details for reviewers <span>Checks, reference, inputs, sources</span></summary>
  <div class="tech-body">
    {missing}
    <h3>Checks and why each limit was chosen</h3>
    {H.criteria_table(m, None)}
    {xb}
    <h3>Reference</h3><p>{ref_desc}</p>{proof_note(sid)}{states}
    {legacy}
    <h3>Promotion checklist</h3>
    <p class="small">Only frozen tests have fixed inputs and answers. This list is computed from the manifest and the published score cards; the rules are in the <a href="../method.html">method</a>.</p>
    {H.checklist_html(items)}
    <h3>Inputs</h3>{H.inputs_table(m)}
    {f'<h3>About this test</h3><div class="prose">{readme_html}</div>' if readme_html else ''}
    <h3>Sources</h3><ul class="cites">{cites}</ul>
    <p class="small">Test {esc(m['test_id'])} · version {esc(m['case_version'])} · data licence {esc(m['provenance']['license'])}</p>
  </div>
</details>"""
    head = f"""<nav class="crumbs" aria-label="Breadcrumb"><a href="../results.html">Tests &amp; results</a> / {esc(group)}</nav>
<header class="case-head">
  <div>
    <div class="chip-row">{_tags(m)}</div>
    <h1>{esc(st['name'])}</h1>
    <p class="lede">{esc(st['question'])}</p>
  </div>
  <div class="case-id">Test {esc(sid)}<br>{esc(_source_short(m))}<br>Version {esc(m['case_version'])}</div>
</header>"""
    kind = (m.get("reference") or {}).get("kind")
    truth = {"analytic": "Exact solution", "exact_states": "Exact, from conservation", "intercomparison": "Known end states",
             "measured": "Laboratory or field measurements", "pinned_engine": "A pinned reference engine"}.get(kind, "")
    n_run = len(runs)
    best_sc = min((x for x in (measures.score(c) for c in runs.values()) if x is not None), default=None)
    result_line = (f"{n_run} model{'s' if n_run != 1 else ''} run, the closest {esc(measures.label(best_sc))}" if n_run else "No model run yet")
    result_link = (f'{result_line}. <a href="#models">See every result</a>' if n_run else result_line)
    live = "".join(panels.get(k, "") for k in ("coupled", "network", "maps"))
    if live:  # the interactive picture replaces the sketch and the network thumbnail
        top = f'<section class="section case-live" id="see">{live}</section>' + (f'<section class="section" style="padding-bottom:0"><h2>Along a line</h2>{figure}</section>' if figure and panels.get("maps") else figure)
        body = f'<div class="wrap">{head}{test_section(m, sid, st, result_link)}{top}{data_card_html(m)}{netsec}{models}{conv_live}{split}{tech}</div>{chart_data}'
    else:
        body = f'<div class="wrap">{head}{test_section(m, sid, st, result_link)}{model_file_card(m)}{figure}{data_card_html(m)}{netsec}{models}{conv_live}{split}{tech}</div>{chart_data}'
    scripts = ('<script src="../static/chart.js" defer></script>' if chart_html else "") + panels.get("scripts", "")
    return layout(st["name"], body, "results.html", depth=1, description=st["question"], scripts=scripts, math=True,
                  og_image=f"assets/og/{sid}.png", path=f"tests/{sid}.html")


# ── score your model ────────────────────────────────────────────────────────


def score_page(manifests: list[dict], checkable: list[dict]) -> str:
    """Pick a test, download it, run it, drop the results, see the score, publish: one page, no tools."""
    import json as _json

    from stories import GROUPS as _G

    checks = {c["sid"] for c in checkable}
    tests = []
    for m in sorted((m for m in manifests if m["status"] != "draft"), key=lambda m: m["test_id"]):
        sid = sid_of(m["test_id"])
        st = story(m)
        setup = m["_case_dir"] / "SETUP.md"
        zp = H.DIST / "data" / "cases" / f"{sid}.zip"
        levels = sorted((m["simulation"].get("mesh_refinement") or {}).get("levels") or [], reverse=True)
        tests.append(dict(sid=sid, name=st["name"], question=st["question"], group=st["group"], version=m["case_version"],
                          check=sid in checks, levels=levels, zip=f"data/cases/{sid}.zip", bytes=zp.stat().st_size if zp.is_file() else 0,
                          setup=H.md(setup.read_text(encoding="utf-8")) if setup.is_file() else ""))
    opts = ""
    for g, gname in _G.items():
        ts = [t for t in tests if t["group"] == g]
        if ts:
            opts += f'<optgroup label="{esc(gname)}">' + "".join(f'<option value="{esc(t["sid"])}">{esc(t["name"])} ({esc(t["sid"])})</option>' for t in ts) + "</optgroup>"
    rest = [t for t in tests if t["group"] not in _G]
    opts += "".join(f'<option value="{esc(t["sid"])}">{esc(t["name"])} ({esc(t["sid"])})</option>' for t in rest)
    body = f"""
<div class="wrap">
<section class="page-head sc-head">
  <h1>Score your model</h1>
  <p class="lede">Run one of our tests in your own software and see how it scores, then put it on the site. No account, terminal or code needed until you publish.</p>
</section>

<section class="sc-steps">
  <article class="card sc-step" id="sc-step1">
    <div class="sc-n">1</div>
    <h2>Pick a test and download it</h2>
    <label class="nv-field">Test <select id="case">{opts}</select></label>
    <p class="muted small" id="sc-q"></p>
    <div class="btns"><a class="btn primary" id="sc-dl" href="#" download>Download the test</a><a class="btn ghost" id="sc-page" href="#">About this test</a></div>
    <p class="small muted" style="margin-top:10px">The download has a page to start from (<code>START_HERE.md</code>), what to build in plain words, ready-made model files where there is a standard format, and results sheets with the positions already filled in.</p>
    <details class="sc-setup" id="sc-setup-box" open><summary>What you will build</summary><div class="prose small" id="sc-setup"></div></details>
  </article>
  <article class="card sc-step">
    <div class="sc-n">2</div>
    <h2>Run it in your software</h2>
    <p>Build the model as described, with the settings you would recommend to a user for this kind of problem. Then fill in the sheets in <code>results/</code>: they already list every position or element, so you only add your numbers.</p>
    <p class="small muted">Column names are read loosely ("Depth (m)" works as well as <code>h</code>), commas, semicolons or tabs all work, and your files can have any names.</p>
  </article>
  <article class="card sc-step">
    <div class="sc-n">3</div>
    <h2>Drop your results here</h2>
    <div class="drop" id="drop">
      <svg width="40" height="40" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="var(--water)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4"/><path d="M7 9l5-5 5 5"/><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg>
      <b>Drop your filled sheets</b>
      <label class="small" for="files">or choose them (all grid sizes at once)</label>
      <input type="file" id="files" accept=".csv,.txt,text/csv" multiple>
      <span class="small">Checked in your browser; nothing is uploaded</span>
    </div>
  </article>
</section>

<section class="section tight"><div class="report" id="report" aria-live="polite"></div></section>

<section class="section tight" id="sc-publish" hidden>
  <div class="card sc-pub">
    <div class="sc-n">4</div>
    <h2>Publish it</h2>
    <p>Five questions, then one file to send through a GitHub form (a free account is needed). A bot scores it with the suite's own scorer and replies within minutes. If the files score without problems, they go on the site automatically, marked <i>submitted by</i> you and your GitHub account. No one approves or holds them back.</p>
    <form id="sc-form" class="sc-form">
      <label class="nv-field">Software <input name="software" required placeholder="e.g. TUFLOW HPC"></label>
      <label class="nv-field">Version <input name="version" required placeholder="the exact release or build"></label>
      <label class="nv-field">Organisation or your name <input name="org" required placeholder="shown as submitted by"></label>
      <label class="nv-field">Licence for the results
        <select name="licence"><option value="CC-BY-4.0">CC BY 4.0 (credit to you)</option><option value="CC0-1.0">CC0 (no conditions)</option></select></label>
      <label class="nv-field sc-wide">Settings you used <textarea name="settings" rows="3" required placeholder="scheme, time step, wet/dry depth… what a user would need to repeat the run"></textarea></label>
      <label class="nv-field sc-wide">Your model files <span class="small muted">(recommended)</span>
        <input type="file" name="model" id="sc-model" multiple>
        <span class="small muted">The project, control and input files your software read, and its output files if you can. They are published with your results, so anyone with the software can check your set-up; without them the result is labelled <i>results only</i>. Up to 20 MB in all; for a whole folder, zip it first.</span></label>
      <label class="sc-check sc-wide"><input type="checkbox" name="consent" required> I ran this test myself (or for the organisation above) and the results may be published.</label>
      <div class="btns sc-wide"><button class="btn primary" type="submit">Make the file and open the form</button></div>
    </form>
    <div id="sc-sent" class="callout" hidden></div>
  </div>
</section>

<section class="section tight">
  <details class="tech"><summary>For developers <span>Command line, pull requests, Parquet</span></summary><div class="tech-body">
    <p>Every check can also be run from a clone of the repository, and results can be sent as a pull request:</p>
<pre><code>pip install -e ".[dev]"
benchmark1d2d score A1F-010 --results mine_dx1.25.csv \\
  --refinement mine_dx10.csv mine_dx5.csv mine_dx2.5.csv mine_dx1.25.csv \\
  --solver-name my-solver --solver-version 1.0</code></pre>
    <p>The <a href="{REPO_URL}/blob/master/docs/submitting.md">submission guide</a> covers the folder format, Parquet and automation. The in-browser check covers {len(checks)} of the {len(tests)} tests; the others are scored by the bot when you publish.</p>
  </div></details>
</section>
</div>
<script type="application/json" id="sc-index">{_json.dumps(dict(tests=tests, repo=REPO_URL))}</script>"""
    return layout("Score your model", body, "score.html",
                  scripts='<script src="https://cdnjs.cloudflare.com/ajax/libs/jszip/3.10.1/jszip.min.js" defer></script><script src="static/check.js" defer></script>',
                  description="Run a test in your own software, check the score in your browser and publish it in a few clicks.")


# ── how it works ────────────────────────────────────────────────────────────



def about_page(manifests: list[dict], runs: dict) -> str:
    """Who runs the suite, how it stays neutral, what it is not, and how to cite it."""
    from benchmark1d2d import evidence as _ev

    live = [m for m in manifests if m["status"] != "draft"]
    n_val = sum(1 for m in live if evidence_kinds.evidence_of(m) == "validation")
    n_frozen = sum(1 for m in manifests if m["status"] == "frozen")
    covered = {c for m in live if runs.get(m["test_id"]) for c in _ev.capabilities_of(m)}
    gaps = [v["name"] for k, v in _ev.CAPABILITIES.items() if k not in covered]
    body = f"""<div class="wrap">
<section class="page-head">
  <h1>About Benchmark1D2D</h1>
  <p class="lede">An open, reproducible body of evidence on whether flood, river, drainage and water-network models get the answers engineers depend on. It is run by software, in the open, so that anyone can check every number and nobody can hold a result back.</p>
</section>
<section class="section grid two about-grid">
  <div class="card"><h2>Who runs it</h2>
    <p>Benchmark1D2D was started and is maintained by Scott Jeffers, with contributions from the modelling community through <a href="{REPO_URL}">GitHub</a>. All code is open source (Apache-2.0); each test's data keeps its own <a href="{BLOB}DATA_LICENSES.md">licence</a>.</p>
    <p>A proposal for an ASCE Environmental &amp; Water Resources Institute (EWRI) task committee on verification and validation evidence is being prepared (<a href="{BLOB}docs/submission/ewri_task_committee_proposal.md">draft</a>). Benchmark1D2D is not an ASCE standard and is not endorsed by ASCE or EWRI.</p></div>
  <div class="card"><h2>How it stays neutral</h2>
    <p>Every result is produced, scored and published by automated runs, with no approval step, notice period or embargo. A developer cannot see results before the public, and cannot stop them being published.</p>
    <p>Only three decisions are left to people: changing the protocol, accepting a new test's reference data, and fixing an adapter when an engine changes its file format. A steering group with balanced seats and published conflict-of-interest declarations is planned to hold them (<a href="{BLOB}GOVERNANCE.md">governance</a>).</p></div>

  <div class="card"><h2>What it is not</h2>
    <ul>
      <li><b>Not a ranking.</b> No model is scored overall, and no number is combined across tests.</li>
      <li><b>Not a certification.</b> A good result on these tests does not make a model fit for your project; it is evidence for your engineering judgement.</li>
      <li><b>Not the last word on settings.</b> Each result publishes its settings and model files. Anyone can <a href="setups.html">propose a better set-up</a>; it is run and shown beside the others, under their name.</li>
    </ul></div>
  <div class="card"><h2>Where the evidence is thin</h2>
    <ul>
      <li>{plural(n_val, "test")} so far compare{"s" if n_val == 1 else ""} models with laboratory or field measurements; the rest use exact solutions or another code. <a href="results.html#in-preparation">Datasets being sought</a></li>
      <li>{"No test is" if n_frozen == 0 else plural(n_frozen, "test") + (" is" if n_frozen == 1 else " are")} frozen yet: a test is frozen once its reference has been reviewed and independent models have run it, so candidate tests may still be corrected.</li>
      {f'<li>No evidence yet on: {esc(", ".join(gaps))}.</li>' if gaps else ''}
      <li>Production software runs on shared cloud machines, so run times are context, not a speed comparison.</li>
    </ul></div>

  <div class="card"><h2>Take part</h2>
    <ul>
      <li><a href="score.html">Run a test in your software</a> and publish the result.</li>
      <li>Hold a dataset a test is waiting for? <a href="{REPO_URL}/issues/new?title=Data%20for%20a%20test%20in%20preparation">Tell us</a>.</li>
      <li>Found a problem with a test, a result or this site? <a href="{REPO_URL}/issues/new">Open an issue</a>; fixes are listed under <a href="reports.html">Reports and audit</a>.</li>
    </ul></div>
  <div class="card"><h2>How to cite</h2>
    <p class="small">Jeffers, S. and contributors. <i>Benchmark1D2D: open verification and validation benchmarks for hydraulic models.</i> {SITE_URL} (accessed <i>date</i>). Cite the test version and the score card's hash for a specific result.</p>
    <p class="small">Machine-readable: <a href="{BLOB}CITATION.cff">CITATION.cff</a>. Literature behind every test: <a href="data/citations.bib">citations.bib</a>.</p></div>
</section>
</div>"""
    return layout("About", body, "about.html",
                  description="Who runs Benchmark1D2D, how it stays neutral, what it is not, where the evidence is thin, and how to cite it.")


def setups_page(runs: dict) -> str:
    """How to propose a better set-up, and every set-up proposed so far with its results."""
    import json as _json

    from benchmark1d2d import setups as _setups

    rows = []
    for f in sorted((H.ROOT / "setups").glob("*/setup.json")):
        if f.parent.name.startswith("_"):
            continue
        try:
            st = _json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        key = "setup-" + f.parent.name
        res = [(tid, c) for tid, by in runs.items() for k, c in by.items() if k == key]
        base = SOLVER.get(st["base"], {})
        sets = ", ".join(f"{k} {v}" for k, v in st["settings"].items())
        links = " ".join(f'<a href="tests/{esc(sid_of(tid))}.html#m-{esc(key)}">{esc(sid_of(tid))} <span class="lb-cell {measures.klass(measures.score(c))}">{esc(measures.short(measures.score(c)))}</span></a>'
                         for tid, c in sorted(res))
        rows.append(f'<tr><td><b>{esc(st["title"])}</b><div class="small muted">{esc(st["proposed_by"])}'
                    f'{(" · GitHub " + esc(st["github_user"])) if st.get("github_user") else ""}{" · developer" if st.get("developer") else ""}</div></td>'
                    f'<td>{esc(base.get("name", st["base"]))} <span class="muted">{esc(base.get("sub", ""))}</span></td>'
                    f'<td><span class="tier-chip">{esc(st.get("tier", "T2"))}</span></td><td><code>{esc(sets)}</code><div class="small muted">{esc(st["reason"])}</div></td>'
                    f'<td>{links or "<span class=muted>running or not run yet</span>"}</td></tr>')
    table = ('<div class="table-scroll"><table class="data"><thead><tr><th>Set-up</th><th>Starts from</th><th>Tier</th><th>Settings and why</th><th>Results</th></tr></thead>'
             f'<tbody>{"".join(rows)}</tbody></table></div>') if rows else '<p class="muted">No set-up has been proposed yet. Be the first.</p>'
    bases = "".join(f"<li>{esc(SOLVER[k]['name'])} <span class=muted>{esc(SOLVER[k]['sub'])}</span>: "
                    f"{ {'swmm': 'keywords in the [OPTIONS] section of the .inp', 'telemac': 'keywords of the steering file (KEYWORD = value)', 'lisflood': 'keywords of the .par file', 'hecras': 'keys of the plan file (Key=value), such as the Courant limits and the 2D iteration tolerances'}.get(fmt) or 'the solver arguments ' + ', '.join(sorted(_setups.KWARGS.get(k, {}))) }</li>"
                    for k, fmt in _setups.BASES.items() if k in SOLVER)
    body = f"""<div class="wrap">
<section class="page-head">
  <h1>Proposed set-ups</h1>
  <p class="lede">A result here is only as good as the model behind it. If you know a solver well and think the suite set it up badly, propose a better set-up: the suite re-runs the model with your settings on its own machines and shows the result beside its own, under your name.</p>
  <p>The maintainers have proposed expert set-ups of their own wherever a model's defaults struggled. <a href="{BLOB}docs/review/expert_setups.md">What each one changes, why it works, and where no setting helps</a>.</p>
</section>
<section class="section grid two">
  <div class="card"><h2>How it works</h2><ol>
    <li>Open a test's <b>Check this result</b> box to see the model's settings, the exact files the solver read and what it wrote.</li>
    <li><a href="{REPO_URL}/issues/new?template=propose-setup.yml">Propose a set-up</a>: the model it starts from, the settings to change, the tests, and why.</li>
    <li>A bot checks it, saves it in <code>setups/</code> and re-runs the model. Results appear on each test page, usually within the hour.</li>
    <li>Your result is shown <b>beside</b> the suite's own, never in its place, and nobody approves or holds it back. It is re-run weekly, so it follows new engine versions.</li>
  </ol></div>
  <div class="card"><h2>The rules</h2><ul>
    <li>Only solver settings can change. What the test defines (geometry, boundaries, friction, the grid, the end time) stays fixed, so every set-up solves the same problem.</li>
    <li><b>T2</b>, an expert's choice, is shown with your name. <b>T1</b> is exactly the developer's own published guidance and must say where that guidance is.</li>
    <li>Developers are invited to propose their recommended set-up for their own software at any time; it is marked as theirs.</li>
    <li>Software the suite cannot run itself: run the test and <a href="score.html">publish your results with your model files</a>, or <a href="{BLOB}docs/owner-runner.md">run it on your own machine through the suite's workflow</a>.</li>
  </ul></div>
</section>
<section class="section" id="propose"><div class="head-row"><h2 style="margin:0">Set-ups proposed so far</h2>
  <a class="btn primary" href="{REPO_URL}/issues/new?template=propose-setup.yml">Propose a set-up</a></div>
  {table}
</section>
<section class="section"><h2>Models the suite can re-run with your settings</h2><ul>{bases}</ul>
  <p class="small muted">More engines follow as their runners learn to apply settings. For any other model, the <a href="score.html">Score your model</a> page takes results you ran yourself.</p></section>
</div>"""
    return layout("Proposed set-ups", body, "setups.html",
                  description="Propose a better set-up for one of the suite's models: it is re-run on the suite's machines and shown beside the suite's own result, under your name.")

def how_page(manifests: list[dict], runs: dict) -> str:
    from benchmark1d2d.catalog.promotion import next_stage as _next_stage
    n_ready = sum(1 for m_ in manifests if m_["status"] == "candidate"
                  and not [b_ for b_ in _next_stage(m_, list((runs.get(m_["test_id"]) or {}).values()))["blockers"] if "review" not in b_["label"].lower()])
    n = len(manifests)
    by_status = {s: sum(1 for m in manifests if m["status"] == s) for s in ("frozen", "candidate", "draft")}
    body = f"""
<div class="wrap">
<section class="page-head">
  <h1>How it works</h1>
  <p class="lede">A benchmark is only useful if its answers are right and its results can be repeated. Here is how this one makes sure of both.</p>
</section>
<section class="section tight">
  <div class="grid how">
    <div class="card"><div class="label">01 — Same inputs</div><p>Every model gets identical terrain, flows and settings. Each file is fixed by a SHA-256 fingerprint, so nobody can quietly change it, and large files are fetched and checked against that fingerprint.</p></div>
    <div class="card"><div class="label">02 — A known right answer</div><p>Exact mathematical solutions (dam breaks, backwater, water hammer), laboratory and field measurements, or — for compatibility — the output of a pinned SWMM or EPANET release.</p></div>
    <div class="card"><div class="label">03 — A result anyone can check</div><p>Every number measured, as a percent difference from the right answer, with the run time, the machine and the engine's own report. Score cards are hashed and signed (with the suite's public development key: the signature shows a card has not changed, not who wrote it); every one shown here is re-run by CI on each change.</p></div>
  </div>
</section>
<section class="section tight">
  <h2>How results are measured</h2>
  <div class="grid">
    <div class="card"><h3>Measurements, not verdicts</h3><p>Each check's error is given as a percentage of the quantity it is an error in (a depth error over the exact mean depth, a front error over the distance the front travels; mass errors are already percentages). A result's score is its largest percent difference over the test's accuracy checks; there is no limit and no pass or fail. Nothing is ranked and no number is combined across tests. Results on a test are listed by configuration tier, and each model's <a href="profiles.html">evidence profile</a> shows, for each capability, what verification, validation and comparison evidence says about it.</p></div>
    <div class="card"><h3>Getting better on finer grids</h3><p>Each test is run on up to four grids and scored on the finest. Every card lists the error on each grid and the rate it shrinks at (the "observed order", as in ASME V&amp;V 20), beside the scheme's design order. The rate is reported, not counted in the score.</p></div>
    <div class="card"><h3>Each check has a reason</h3><p>Every check is written down with why it was chosen and what its percentage is of (the exact mean depth, the distance a front travels). Mass errors, timing errors (in seconds) and NSEs are shown in their own columns, not folded into the score. Open any test's technical details to read them.</p></div>
  </div>
</section>
<section class="section tight">
  <h2>Production software, run fairly</h2>
  <p>Production models are installed from their official sources by automated jobs and run with their defaults. The inputs, the run length, the boundaries and the output format are set for every model; any other setting the suite changes (a time-step limit, a minimum surface area, an iteration tolerance) is named on each result under "Settings". When a model fails, its card says so and why, and the run can be reproduced from the repository.</p>
  <div class="grid narrow">
    <div class="card"><h3>HEC-RAS 7.0 (and 6.6)</h3><p>Installed silently on a Windows runner from HEC's release (installer fingerprint pinned), projects written as plain text, run headless with ras-commander. 6.6 is kept as the previous release.</p></div>
    <div class="card"><h3>TELEMAC-2D 9.1</h3><p>openTELEMAC from conda-forge, finite-volume settings by default.</p></div>
    <div class="card"><h3>ANUGA, GeoClaw, LISFLOOD-FP</h3><p>Built from their official releases weekly; LISFLOOD-FP's three CPU solvers are scored separately.</p></div>
    <div class="card"><h3>SWMM and EPANET</h3><p>Pinned releases (SWMM 5.2.4, EPANET 2.2) define the compatibility answers; a second build of each checks the answer does not depend on the compiler.</p></div>
  </div>
</section>
<section class="section tight" id="modeller">
  <h2>Is it the software, or the modeller?</h2>
  <p>A result is only as good as the model behind it, and someone who knows a program well might set it up better than the suite did. The suite does not ask you to trust its set-ups; it makes every one checkable and challengeable.</p>
  <div class="grid">
    <div class="card"><h3>Check any result</h3><p>Every result's <b>Check this result</b> box gives the settings changed from the engine's defaults and why, the exact files the solver read, what it wrote, the signed score card and the commands to run it again.</p></div>
    <div class="card"><h3>Propose a better set-up</h3><p>For SWMM, OpenSWMM, TELEMAC and LISFLOOD-FP, <a href="setups.html">propose different settings</a>: the suite re-runs the model with them on its own machines and shows the result beside its own, under your name. Developers are invited to send their own recommended set-ups.</p></div>
    <div class="card"><h3>See how much the set-up matters</h3><p>Each model is re-run with one documented option changed at a time. Where the range is wide, the test page says the set-up matters as much as the software; where it is narrow, the set-up is not the story.</p></div>
  </div>
  <p class="small muted" style="margin-top:12px">Every result is labelled with who ran it: the suite, a proposed set-up run by the suite, the software's owner on their own machine, or a submitter (with or without model files). Software the suite cannot run can join through its owner's machine; see the <a href="{REPO_URL}/blob/master/docs/owner-runner.md">guide</a>.</p>
</section>
<section class="section tight">
  <h2>How tests grow up</h2>
  <div class="grid narrow">
    <div class="card"><h3>Draft · {by_status['draft']}</h3><p>Defined, but waiting on data or a verified answer.</p></div>
    <div class="card"><h3>Candidate · {by_status['candidate']}</h3><p>Inputs, answer and limits published, and at least one model scored.</p></div>
    <div class="card"><h3>Frozen · {by_status['frozen']}</h3><p>Reviewed, run by independent models, and fixed: a change to a frozen test makes a new version.{(f" None yet. {plural(n_ready, 'test')} meet{'s' if n_ready == 1 else ''} every computed rule and wait{'s' if n_ready == 1 else ''} only on one recorded review of the reference, the single step people take." if n_ready else " None yet: each candidate still has a computed rule to meet, listed on its page.") if by_status["frozen"] == 0 else ""}</p></div>
  </div>
  <p class="muted" style="margin-top:16px">{n} tests in all. The rules for each step are in the <a href="method.html">method</a>.</p>
</section>
<section class="section tight">
  <h2>Go deeper</h2>
  <div class="grid">
    <a class="card" href="method.html"><div class="kicker">Method</div><h3>Evidence protocol</h3><p>Three kinds of evidence, configuration tiers, convergence, promotion rules and the literature behind every test.</p></a>
    <a class="card" href="reports.html"><div class="kicker">Audit</div><h3>Reports and fixes</h3><p>Every problem found in the suite itself, and what was done about it.</p></a>
    <a class="card" href="corpus.html"><div class="kicker">Real models</div><h3>The SWMM corpus</h3><p>1,400 real SWMM models used to compare engine versions.</p></a>
    <a class="card" href="downloads.html"><div class="kicker">Data</div><h3>Downloads</h3><p>Every input, score card and schema, with fingerprints.</p></a>
  </div>
</section>
</div>"""
    return layout("How it works", body, "how-it-works.html", description="How the benchmark keeps its answers right and its results repeatable.")


def hash_redirect(fallback: str = "results.html") -> str:
    """A retired viewer: send ``page.html#TEST`` (or ``#TEST:node:id``) to that test's own page, which now holds the viewer."""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Moved</title><meta name="robots" content="noindex">
<script>(function(){{var h=decodeURIComponent((location.hash||"").slice(1)),sid=h.split(":")[0];
location.replace(/^[A-Z0-9-]+$/.test(sid)?"tests/"+sid+".html#"+(h.indexOf(":")>0?h:"see"):"{fallback}");}})();</script>
</head><body><p>This viewer is now part of each test's page. <a href="{fallback}">Browse every test</a>.</p></body></html>"""


def redirect(to: str) -> str:
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Moved</title><meta http-equiv="refresh" content="0; url={esc(to)}">'
            f'<link rel="canonical" href="{esc(to)}"><p>This page moved to <a href="{esc(to)}">{esc(to)}</a>.</p>')


PROVENANCE = {
    "suite": ("Run by the suite", "Installed from the official source and run on the suite's own machines; anyone can re-run it with the steps under Check this result."),
    "setup": ("Proposed set-up, run by the suite", "Someone who knows this software proposed the settings; the suite applied them to its own model files and ran it on its own machines."),
    "owner": ("Run on the owner's machine", "Run by the software's owner on their own licensed machine, through the suite's workflow, which sent the test, scored the results and recorded the run."),
    "submitted_files": ("Submitted, with model files", "Run by the submitter and scored by the suite; the model files are published, so anyone with a licence can check it."),
    "submitted": ("Submitted results only", "Run by the submitter and scored by the suite; no model files were published, so it cannot be re-run from here."),
}


def provenance(key: str, card: dict | None = None) -> str:
    """Who ran a result, and whether anyone can check it: one of PROVENANCE's keys."""
    kind = SOLVER.get(key, {}).get("kind")
    solver = (card or {}).get("solver") or {}
    if kind == "setup":
        return "setup"
    if solver.get("run_by") == "owner":
        return "owner"
    if kind == "submitted":
        return "submitted_files" if solver.get("model_files") else "submitted"
    return "suite"


def provenance_chip(key: str, card: dict | None = None) -> str:
    p = provenance(key, card)
    label, why = PROVENANCE[p]
    return f'<span class="prov prov-{p}" title="{esc(why)}">{esc(label)}</span>'


def HOLD(key: str) -> str | None:  # noqa: N802 - a constant-like rule
    """Why a result carries a label: a submitted results file that the suite's CI has not reproduced (review F4)."""
    if SOLVER.get(key, {}).get("kind") == "submitted":
        return "not run on the suite's machines"
    return None


def ORDER(runs_on_test: dict) -> list[dict]:  # noqa: N802
    """The results on one test, by configuration tier and then the model registry's order (never by score)."""
    return measures.rows_for_test(runs_on_test, SOLVERS_ORDER({s_["key"] for s_ in SOLVERS}), tier_of=tier_of, hold=HOLD)


# Who makes each model and how it is licensed (shown on the evidence profiles)
_META = [
    ("demo", "Benchmark1D2D", "Open (Apache-2.0)"),
    ("swmm-anuga", "Benchmark1D2D coupler", "Open (Apache-2.0)"),
    ("epanet", "US EPA", "Open (public domain)"),
    ("hecras", "US Army Corps of Engineers (HEC)", "Free, closed source"),
    ("telemac", "openTELEMAC consortium", "Open (GPL-3.0)"),
    ("anuga", "Geoscience Australia and ANU", "Open (Apache-2.0)"),
    ("geoclaw", "Clawpack developers", "Open (BSD-3)"),
    ("lisflood", "University of Bristol", "Open (GPL-3.0)"),
    ("swmm5", "US EPA", "Open (public domain)"),
    ("openswmm", "HydroCouple", "Open (MIT)"),
    ("hydra", "NEER AI", "AGPL-3.0 or commercial"),
    ("hydronet", "Penn State", "Open (MIT)"),
    ("wntr", "US EPA and Sandia", "Open (BSD-3)"),
    ("tsnet", "University of Texas at Austin", "Open (MIT)"),
    ("basilisk", "Basilisk (S. Popinet, CNRS)", "Open (GPL-3.0)"),
    ("landlab", "Landlab (CSDMS)", "Open (MIT)"),
]


def model_meta(key: str) -> dict:
    for pre, org, lic in _META:
        if key.startswith(pre):
            return {"org": org, "licence": lic, "open": lic.startswith("Open")}
    return {"org": "", "licence": "", "open": False}
