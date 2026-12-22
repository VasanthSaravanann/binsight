#!/usr/bin/env python3
"""SurveyMonkey setup for the BinSight demo survey.

Free-plan aware:
  - 10 questions max, no skip logic (Standard-plan feature), collectors created in UI.
  - API quota (draft/private app): 120 req/min, 500 req/day, resets 00:00 UTC.
    This client enforces 0.6 s spacing, a UTC-day counter, and a hard stop at 400/day.
  - Every response is cached to data/sm_snapshot.json.

Idempotent: if a survey with TITLE exists, reuse it and only fill missing questions.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
QUOTA_FILE = DATA / ".sm_quota.json"
SNAPSHOT = DATA / "sm_snapshot.json"

BASE = "https://api.surveymonkey.com"
TITLE = "Resident Recycling & Barriers Survey — Melbourne & Sydney"
DESCRIPTION = "Resident recycling and barriers survey (BinSight). 10 questions on the free plan (no skip logic — conditional branch resolved in analysis, rule R-10)."

MIN_GAP_S = 0.6
DAILY_HARD_STOP = 400

# 10 questions. family/subtype choices follow what the API actually accepted on 2026-12-22:
#   open_ended/single  -> 201
#   multiple_choice/vertical -> 201   (single_choice returned 400 ValidationError)
#   matrix/single -> 201 only when BOTH answers.rows and answers.choices are supplied
QUESTIONS = [
    {"family": "open_ended", "subtype": "single",
     "headings": [{"heading": "What is your building ID? (e.g. MEL-012 or SYD-004)"}]},
    {"family": "multiple_choice", "subtype": "vertical",
     "headings": [{"heading": "Which city is your building in?"}],
     "answers": {"choices": [{"text": "Melbourne"}, {"text": "Sydney"}]}},
    {"family": "multiple_choice", "subtype": "vertical",
     "headings": [{"heading": "Does your building have FOGO (food and garden organics) bins?"}],
     "answers": {"choices": [{"text": "Yes"}, {"text": "No"}, {"text": "Not sure"}]}},
    {"family": "multiple_choice", "subtype": "vertical",
     "headings": [{"heading": "If your building has FOGO bins, how often do you use them?"}],
     "answers": {"choices": [{"text": "Every time"}, {"text": "Sometimes"}, {"text": "Never"}]}},
    {"family": "multiple_choice", "subtype": "vertical",
     "headings": [{"heading": "What is the biggest barrier to recycling properly where you live?"}],
     "answers": {"choices": [{"text": "Signage unclear"}, {"text": "Bins overflow"},
                             {"text": "No space in the bin room"}, {"text": "Don't know what goes where"},
                             {"text": "No FOGO bins"}]}},
    {"family": "matrix", "subtype": "single",
     "headings": [{"heading": "How much do you agree about your bin room?"}],
     "answers": {"rows": [{"text": "Instructions are clear"},
                          {"text": "Bin labels are clear"},
                          {"text": "The bin room is clean"},
                          {"text": "There is enough space in the bin room"}],
                 "choices": [{"text": "Strongly disagree"}, {"text": "Disagree"}, {"text": "Neutral"},
                             {"text": "Agree"}, {"text": "Strongly agree"}]}},
    {"family": "multiple_choice", "subtype": "vertical",
     "headings": [{"heading": "Which waste stream is most confusing to you?"}],
     "answers": {"choices": [{"text": "Landfill"}, {"text": "Recycling"},
                             {"text": "FOGO"}, {"text": "Glass"}]}},
    {"family": "multiple_choice", "subtype": "vertical",
     "headings": [{"heading": "Have you received bin-sorting information from your building manager?"}],
     "answers": {"choices": [{"text": "Yes"}, {"text": "No"}, {"text": "Not sure"}]}},
    {"family": "multiple_choice", "subtype": "vertical",
     "headings": [{"heading": "How confident are you about what goes in each bin?"}],
     "answers": {"choices": [{"text": "Very unconfident"}, {"text": "Unconfident"}, {"text": "Neutral"},
                             {"text": "Confident"}, {"text": "Very confident"}]}},
    {"family": "open_ended", "subtype": "single",
     "headings": [{"heading": "What stops you from recycling properly?"}]},
]


def token() -> str:
    import os
    t = os.environ.get("SURVEYMONKEY_TOKEN")
    if t:
        return t
    r = subprocess.run(["security", "find-generic-password", "-s", "SurveyMonkey API",
                        "-a", "surveymonkey", "-w"], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("No SurveyMonkey token in env or keychain")
    return r.stdout.strip()


TOK = token()
_last_call = 0.0


def _quota_load() -> dict:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if QUOTA_FILE.exists():
        q = json.loads(QUOTA_FILE.read_text())
        if q.get("utc_date") == today:
            return q
    return {"utc_date": today, "calls": 0}


def _quota_bump() -> dict:
    q = _quota_load()
    q["calls"] += 1
    if q["calls"] > DAILY_HARD_STOP:
        raise SystemExit(f"Daily hard stop reached ({DAILY_HARD_STOP}); quota resets 00:00 UTC")
    QUOTA_FILE.write_text(json.dumps(q))
    return q


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    global _last_call
    gap = time.time() - _last_call
    if gap < MIN_GAP_S:
        time.sleep(MIN_GAP_S - gap)
    q = _quota_bump()
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Authorization": f"Bearer {TOK}",
                                          "Content-Type": "application/json",
                                          "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            status, payload = resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        status, payload = e.code, json.loads(e.read().decode() or "{}")
    _last_call = time.time()
    print(f"  {method} {path} -> {status} (calls today: {q['calls']})", file=sys.stderr)
    return status, payload


def _with_position(question: dict, pos: int) -> dict:
    q = dict(question)
    q["position"] = pos
    # Only multiple_choice answers take position/visible on choices.
    # matrix (rows + choices) and open_ended are accepted as plain text objects.
    if q.get("family") == "multiple_choice" and "answers" in q:
        q["answers"] = dict(q["answers"])
        q["answers"]["choices"] = [dict(c, position=i + 1, visible=True)
                                   for i, c in enumerate(q["answers"]["choices"])]
    return q


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    snap: dict = {}
    if SNAPSHOT.exists():
        snap = json.loads(SNAPSHOT.read_text())

    st, me = call("GET", "/v3/users/me")
    print("users/me:", st, me.get("account_type"), me.get("email"))
    if st != 200:
        raise SystemExit(f"users/me failed: {me}")

    st, surveys = call("GET", "/v3/surveys?per_page=100")
    existing = None
    if st == 200:
        existing = next((s for s in surveys.get("data", []) if s.get("title") == TITLE), None)

    if existing:
        survey_id = existing["id"]
        print("Reusing survey", survey_id)
    else:
        st, created = call("POST", "/v3/surveys", {"title": TITLE, "language": "en"})
        if st not in (200, 201):
            raise SystemExit(f"survey create failed: {st} {created}")
        survey_id = created["id"]
        print("Created survey", survey_id)

    st, pages = call("GET", f"/v3/surveys/{survey_id}/pages")
    page_id = pages["data"][0]["id"]
    st, qpage = call("GET", f"/v3/surveys/{survey_id}/pages/{page_id}/questions")
    have = {q.get("position"): q for q in qpage.get("data", [])} if st == 200 else {}
    print("existing questions:", len(have))

    for i, qdef in enumerate(QUESTIONS, start=1):
        if i in have:
            continue
        st, resp = call("POST", f"/v3/surveys/{survey_id}/pages/{page_id}/questions",
                        _with_position(qdef, i))
        if st not in (200, 201):
            raise SystemExit(f"question {i} failed: {st} {json.dumps(resp)[:500]}")
        print(f"  q{i} -> {resp.get('id')}")

    st, details = call("GET", f"/v3/surveys/{survey_id}/details")
    st2, collectors = call("GET", f"/v3/surveys/{survey_id}/collectors")
    cols = collectors.get("data", []) if st2 == 200 else []
    for c in cols:                       # list endpoint omits the weblink url -> fetch detail
        st3, det = call("GET", f"/v3/collectors/{c['id']}")
        if st3 == 200:
            c["url"] = det.get("url")
            c["status"] = det.get("status")

    snap = {
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "survey_id": survey_id,
        "title": TITLE,
        "page_id": page_id,
        "details": details,
        "collectors": cols if st2 == 200 else {"error": collectors},
        "quota": _quota_load(),
    }
    SNAPSHOT.write_text(json.dumps(snap, indent=1))
    n_q = len(details.get("pages", [{}])[0].get("questions", [])) if isinstance(details, dict) else "?"
    print(f"snapshot -> {SNAPSHOT} | questions: {n_q} | collectors: {len(snap['collectors'])}")


if __name__ == "__main__":
    main()
