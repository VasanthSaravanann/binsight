#!/usr/bin/env python3
"""Replace PENDING_COLLECTOR_ID placeholders in sm_responses_demo.json with the real
collector ids from data/sm_snapshot.json (Melbourne -> MEL collector, Sydney -> SYD collector).

Run after the two weblink collectors are created in the SurveyMonkey UI and the snapshot is
refreshed with `scripts/sm_setup.py`.

Usage: ./.venv/bin/python scripts/sm_link_collectors.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def main() -> None:
    snap = json.loads((DATA / "sm_snapshot.json").read_text())
    collectors = snap.get("collectors") or []
    if not collectors:
        raise SystemExit("No collectors in data/sm_snapshot.json — create the two UI weblink "
                         "collectors, then run `scripts/sm_setup.py` (read-only) to refresh.")
    by_name = {c.get("name", "").lower(): c["id"] for c in collectors}
    mel = by_name.get("melbourne")
    syd = by_name.get("sydney")
    if not (mel and syd):
        names = ", ".join(f"{c.get('name')}={c['id']}" for c in collectors)
        raise SystemExit(f"Need collectors named 'Melbourne' and 'Sydney'; found: {names}")

    path = DATA / "sm_responses_demo.json"
    doc = json.loads(path.read_text())
    n = 0
    for r in doc["data"]:
        city_q = next((q for q in r["questions"] if q["id"] == snap_q(snap, 2)), None)
        city = city_q["answers"][0]["text"] if city_q else "Melbourne"
        r["collector_id"] = mel if city == "Melbourne" else syd
        n += r["collector_id"] != "PENDING_COLLECTOR_ID"
    path.write_text(json.dumps(doc, indent=1))
    print(f"linked {n} responses: MEL={mel} SYD={syd}")


def snap_q(snap: dict, position: int) -> str:
    return snap["details"]["pages"][0]["questions"][position - 1]["id"]


if __name__ == "__main__":
    main()
