#!/usr/bin/env python3
"""One command rebuilds the whole BinSight demo dataset (Day 2).

    ./.venv/bin/python scripts/run_all.py

Steps: fixtures (deterministic, seed 20261222) -> SurveyMonkey collector ids re-linked from snapshot
-> QA pipeline (rules + scored QA Scorecard + metrics.json) -> Excel workbooks -> portal + council brief.

Reproducible: the metrics sha256 is computed without generated_at, so two runs give the same hash.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
PY = sys.executable
OUT = ROOT / "outputs"
PORTAL_DATA = ROOT / "portal" / "data"


def run(script: str, *args: str) -> None:
    t0 = time.time()
    r = subprocess.run([PY, str(SCRIPTS / script), *args], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"FAILED {script}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
        sys.exit(r.returncode)
    tail = (r.stdout.strip().splitlines() or [""])[-1]
    print(f"  {script:<22} {time.time() - t0:4.1f}s  {tail[:110]}")


def main() -> None:
    batch2 = "--batch2" in sys.argv
    print("run_all: rebuilding demo dataset" + (" (batch 2 maintenance simulation)" if batch2 else " (batch 1 baseline)"))
    run("build_fixtures.py")
    (ROOT / "data" / ".batch_state").write_text("1\n")
    if not batch2:
        # batch-1 baseline uses the pre-correction Fulcrum export (contains the planted MEL_04 typo)
        arch = ROOT / "data" / "batch1" / "parent_export_batch1.csv"
        live = ROOT / "data" / "apartment_waste_audit" / "apartment_waste_audit.csv"
        if arch.exists():
            shutil.copy2(arch, live)
    if batch2:
        run("build_batch2.py")
    run("sm_link_collectors.py")
    run("qa_pipeline.py")
    run("make_workbooks.py")
    run("make_portal.py")

    m = json.loads((OUT / "metrics.json").read_text())
    p = json.loads((PORTAL_DATA / "metrics.json").read_text())
    assert m["meta"]["sha256"] == p["meta"]["sha256"], "portal metrics drifted from outputs/metrics.json"
    assert (OUT / "metrics.json").read_bytes() == (PORTAL_DATA / "metrics.json").read_bytes(), \
        "outputs/metrics.json and portal/data/metrics.json differ byte-wise"
    assert (ROOT / "portal" / "downloads" / "bin_records_clean.csv").read_bytes() == \
        (ROOT / "data" / "clean" / "bin_records_clean.csv").read_bytes(), "portal download copy is stale"

    qa = m["qa"]
    print("\nsummary")
    print(f"  metrics sha256 : {m['meta']['sha256']}")
    print(f"  buildings      : {m['counts']['buildings']}  | bin records clean {m['counts']['bin_records_clean']} "
          f"| survey responses clean {m['counts']['survey_responses_clean']}")
    print(f"  QA             : caught {qa['caught']['total']}/{qa['planted']['total']} "
          f"(audit {qa['caught']['audit']}/{qa['planted']['audit']}, survey {qa['caught']['survey']}/{qa['planted']['survey']}) "
          f"| rows {qa['exception_rows']} | FP {qa['false_positives']} | precision {qa['precision']}")
    print(f"  headline       : diversion {100 * m['overall']['diversion_rate']:.1f}% | contamination "
          f"{100 * m['overall']['contamination_rate']:.1f}% | recycling contamination "
          f"{100 * m['overall']['recycling_contamination_rate']:.1f}%")
    print(f"  linkage        : n {m['linkage']['n']} | rho {m['linkage']['rho']} | p {m['linkage']['p_perm']} "
          f"| quartile ratio {m['linkage']['quartile_gap']['ratio']}")

    # gates
    assert qa["recall"]["total"] == 1.0 and qa["recall"]["audit"] == 1.0 and qa["recall"]["survey"] == 1.0
    assert qa["exception_rows"] == qa["planted"]["total"] + 3 and qa["false_positives"] <= 2
    print("\nrun_all: gates passed")


if __name__ == "__main__":
    main()
