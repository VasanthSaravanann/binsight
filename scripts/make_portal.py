#!/usr/bin/env python3
"""Build the static 3-tab portal + the 1-page council brief PDF from metrics.json (Day 2).

portal/index.html · styles.css · app.js · data/metrics.json · downloads/{xlsx,csv,pdf}
outputs/council_brief.html -> outputs/Council_Brief.pdf (Chrome headless print)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
CLEAN = ROOT / "data" / "clean"
PORTAL = ROOT / "portal"
DL = PORTAL / "downloads"
def find_chrome() -> str | None:
    """Locate a headless-capable Chrome/Chromium on macOS or Linux CI."""
    cands = [os.environ.get("CHROME_BIN", ""),
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    cands += [shutil.which(x) or "" for x in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")]
    for c in cands:
        if c and Path(c).exists():
            return c
    return None

BANNER = ""


def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


# ------------------------------------------------------------------ brief html (print CSS, A4)
def brief_html(m: dict) -> str:
    ov, qa, lk, cs = m["overall"], m["qa"], m["linkage"], m["city_stats"]
    qg = lk["quartile_gap"]
    sha = m["meta"]["sha256"][:12]
    streams = m["stream_stats"]
    mx = max(s["contamination_rate"] for s in streams) or 1
    stream_bars = "".join(
        f'<div class="bar-row"><span class="lbl">{s["stream"]}</span>'
        f'<span class="bar"><i style="width:{max(2, 100 * s["contamination_rate"] / mx):.0f}%"></i></span>'
        f'<span class="val">{pct(s["contamination_rate"])}</span></div>' for s in streams)
    bars = m["barriers"][:5]
    mb = max(b["count"] for b in bars) or 1
    barrier_bars = "".join(
        f'<div class="bar-row"><span class="lbl sm">{b["barrier"]}</span>'
        f'<span class="bar"><i class="alt" style="width:{max(2, 100 * b["count"] / mb):.0f}%"></i></span>'
        f'<span class="val">{b["count"]}</span></div>' for b in bars)
    takeaways = [
        f"Across {m['counts']['buildings']} apartment buildings, <b>{pct(ov['diversion_rate'])}</b> of bin mass was diverted from landfill "
        f"(Melbourne {pct(cs['Melbourne']['diversion_rate'])}; Sydney {pct(cs['Sydney']['diversion_rate'])}).",
        f"Recycling is the quality problem: <b>{pct(ov['recycling_contamination_rate'])}</b> of recycling bins carried "
        f"contamination. Top categories: " + ", ".join(f"{t['category']} ({t['count']})" for t in ov["top_categories"]) + ".",
        f"Buildings whose residents rate signage clarity lowest carry <b>{qg['ratio']}×</b> the mean recycling "
        f"contamination of the highest-clarity quartile ({pct(qg['low_clarity_mean'])} vs {pct(qg['high_clarity_mean'])}, "
        f"ρ = {lk['rho']}, n = {lk['n']}).",
        f"Data quality: <b>{qa['exception_rows']}</b> records were flagged for review; the QA pipeline caught "
        f"<b>{qa['caught']['total']}/{qa['planted']['total']}</b> planted defects with {qa['false_positives']} false positives.",
    ]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Council Brief — BinSight</title>
<style>
@page {{ size: A4; margin: 12mm; }}
* {{ box-sizing: border-box; }}
body {{ font-family: -apple-system, "Helvetica Neue", Arial, sans-serif; color: #1c2333; margin: 0; font-size: 10.5pt; line-height: 1.42; }}
.banner {{ background:#fff2cc; color:#7f6000; font-size:8pt; padding:6px 10px; border-radius:4px; margin-bottom:10px; }}
h1 {{ font-size: 21pt; margin: 0 0 2px; color:#1f3864; letter-spacing:-0.01em; }}
.sub {{ color:#5b6474; font-size: 9.5pt; margin: 0 0 12px; }}
ul {{ margin: 0 0 12px; padding-left: 16px; }}
li {{ margin-bottom: 6px; }}
.grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 10px; }}
.card {{ border: 1px solid #d5dbe6; border-radius: 6px; padding: 10px 12px; }}
.card h2 {{ font-size: 10.5pt; margin: 0 0 8px; color: #1f3864; }}
.bar-row {{ display:flex; align-items:center; gap:6px; margin: 4px 0; font-size: 9pt; }}
.bar-row .lbl {{ width: 78px; flex: none; }} .bar-row .lbl.sm {{ width: 110px; font-size: 8.4pt; }}
.bar-row .bar {{ flex:1; background:#eef1f6; height:9px; border-radius:5px; overflow:hidden; }}
.bar-row .bar i {{ display:block; height:100%; background:#2f6b4f; }}
.bar-row .bar i.alt {{ background:#3d5a9e; }}
.bar-row .val {{ width: 42px; text-align:right; flex:none; font-variant-numeric: tabular-nums; }}
table {{ width:100%; border-collapse: collapse; font-size: 9pt; }}
td, th {{ text-align:left; padding: 3px 4px; border-bottom: 1px solid #e3e7ee; }}
th {{ color:#5b6474; font-weight:600; }}
.foot {{ margin-top: 10px; color:#5b6474; font-size: 7.6pt; border-top:1px solid #d5dbe6; padding-top:6px; }}
</style></head><body>
<h1>Council Brief</h1>
<p class="sub">BinSight · {m['counts']['buildings']} apartment buildings · {m['counts']['buildings_melbourne']} Melbourne (VIC 4-stream) · {m['counts']['buildings_sydney']} Sydney (NSW 3-stream) ·
generated {m['meta']['generated_at'][:10]} · sha {sha} · seed {m['meta']['seed']}</p>
<ul>{''.join(f'<li>{t}</li>' for t in takeaways)}</ul>
<div class="grid">
  <div class="card"><h2>Contamination rate by stream</h2>{stream_bars}</div>
  <div class="card"><h2>Top five resident barriers (responses)</h2>{barrier_bars}</div>
</div>
<div class="card"><h2>City comparison (rates; stream sets differ by state)</h2>
<table>
<tr><th>Metric</th><th>Melbourne</th><th>Sydney</th></tr>
<tr><td>Landfill diversion rate</td><td>{pct(cs['Melbourne']['diversion_rate'])}</td><td>{pct(cs['Sydney']['diversion_rate'])}</td></tr>
<tr><td>Overall contamination rate</td><td>{pct(cs['Melbourne']['contamination_rate'])}</td><td>{pct(cs['Sydney']['contamination_rate'])}</td></tr>
<tr><td>Recycling contamination rate</td><td>{pct(cs['Melbourne']['recycling_contamination_rate'])}</td><td>{pct(cs['Sydney']['recycling_contamination_rate'])}</td></tr>
<tr><td>Resident clarity score (1–5)</td><td>{cs['Melbourne']['sentiment_clarity']}</td><td>{cs['Sydney']['sentiment_clarity']}</td></tr>
<tr><td>Residents reporting FOGO bins</td><td>{pct(cs['Melbourne']['fogo_bin_yes_share'])}</td><td>{pct(cs['Sydney']['fogo_bin_yes_share'])}</td></tr>
</table></div>
<p class="foot">Definitions: diversion rate = 1 − landfill kg / total kg (mass-based, clean weights);
contamination rate = contaminated bin records / bin records. Demo dataset: the clarity-to-contamination
relationship is designed into the generated data, not an empirical finding. QA: {qa['caught']['total']}/{qa['planted']['total']}
planted defects caught, {qa['false_positives']} false positives from {qa['exception_rows']} exception rows.
Full data: metrics.json (sha {sha}).</p>
</body></html>"""


# ------------------------------------------------------------------ portal assets
STYLES = r"""
:root{--navy:#1f3864;--ink:#1c2333;--muted:#5b6474;--line:#d9dee8;--bg:#f5f7fa;--card:#fff;
--green:#2f6b4f;--blue:#3d5a9e;--amber:#b26a00;--red:#b3261e;}
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
color:var(--ink);background:var(--bg);font-size:15px;line-height:1.5}
header.top{background:var(--navy);color:#fff;padding:20px 28px 16px;display:flex;justify-content:space-between;
gap:16px;align-items:flex-start;flex-wrap:wrap}
header.top h1{margin:0;font-size:22px;letter-spacing:-.01em}
.tag{font-size:11px;text-transform:uppercase;letter-spacing:.06em;background:#fff2;padding:3px 8px;border-radius:20px;
vertical-align:middle;margin-left:6px;font-weight:600}
.sub{margin:4px 0 0;color:#c9d3e6;font-size:13px}
.stamp{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11.5px;color:#c9d3e6;text-align:right;white-space:nowrap}
.banner{background:#fff2cc;color:#7f6000;font-size:12px;padding:8px 28px;border-bottom:1px solid #eadfae}
nav{display:flex;gap:6px;padding:14px 28px 0;background:var(--bg);border-bottom:1px solid var(--line)}
nav button{border:1px solid var(--line);border-bottom:none;background:#eaeef5;color:var(--ink);padding:9px 18px;
border-radius:8px 8px 0 0;font-size:14px;font-weight:600;cursor:pointer}
nav button[aria-selected="true"]{background:#fff;color:var(--navy);position:relative;top:1px}
main{max-width:1080px;margin:0 auto;padding:18px 28px 10px}
section[role="tabpanel"]{display:none}
section[role="tabpanel"].active{display:block}
h2{font-size:17px;margin:22px 0 8px;color:var(--navy)}
h2:first-child{margin-top:4px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:10px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.kpi .v{font-size:24px;font-weight:700;letter-spacing:-.02em;color:var(--navy)}
.kpi .l{font-size:12px;color:var(--muted);margin-top:2px}
.kpi .n{font-size:11px;color:var(--muted);margin-top:4px}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:8px;
overflow:hidden;font-size:13px}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid #edf0f5}
th{background:#eef1f7;color:#334;font-weight:600;font-size:12px}
#qa-rules td:first-child,#qa-rules th:first-child{white-space:nowrap}
tr:last-child td{border-bottom:none}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.bar-row{display:flex;align-items:center;gap:8px;margin:5px 0;font-size:13px}
.bar-row .lbl{width:190px;flex:none;color:var(--ink)}
.bar-row .bar{flex:1;background:#e9edf4;height:11px;border-radius:6px;overflow:hidden}
.bar-row .bar i{display:block;height:100%;background:var(--green)}
.bar-row .bar i.alt{background:var(--blue)}
.bar-row .val{width:56px;text-align:right;flex:none;color:var(--muted);font-variant-numeric:tabular-nums}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin-bottom:12px}
.card h3{margin:0 0 8px;font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media(max-width:760px){.two{grid-template-columns:1fr}.bar-row .lbl{width:120px}}
.dl{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}
.dl a{display:inline-block;background:var(--navy);color:#fff;text-decoration:none;padding:8px 14px;
border-radius:8px;font-size:13px;font-weight:600}
.dl a.ghost{background:#fff;color:var(--navy);border:1px solid var(--line)}
.collectors{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.collector a{font-family:ui-monospace,Menlo,monospace;font-size:12.5px;color:var(--blue);word-break:break-all}
.muted{color:var(--muted);font-size:12.5px}
.pill{display:inline-block;padding:2px 8px;border-radius:12px;font-size:11.5px;font-weight:600;background:#e8f0ea;color:#22603f}
.pill.warn{background:#fff2cc;color:#7f6000}
input,select{font:inherit;padding:6px 9px;border:1px solid var(--line);border-radius:7px;background:#fff}
.controls{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px}
.tablewrap{max-height:360px;overflow:auto;border:1px solid var(--line);border-radius:8px}
.tablewrap table{border:none}
footer{border-top:1px solid var(--line);margin-top:18px;padding:14px 28px 22px;color:var(--muted);font-size:12px;
max-width:1080px;margin-left:auto;margin-right:auto}
footer code{font-family:ui-monospace,Menlo,monospace}
"""

HTML = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BinSight — waste audit &amp; QA portal</title>
<link rel="stylesheet" href="styles.css">
</head>
<body>
<header class="top">
  <div>
    <h1>BinSight <span class="tag">waste audit &amp; QA</span></h1>
    <p class="sub" id="subtitle">Multi-unit waste audit &amp; resident survey · Melbourne &amp; Sydney</p>
  </div>
  <div class="stamp" id="stamp">loading…</div>
</header>

<nav role="tablist" aria-label="Portal sections">
  <button role="tab" id="tabbtn-data" aria-controls="tab-data" aria-selected="true" data-tab="data">Data &amp; QA</button>
  <button role="tab" id="tabbtn-survey" aria-controls="tab-survey" aria-selected="false" data-tab="survey">Survey</button>
  <button role="tab" id="tabbtn-reporting" aria-controls="tab-reporting" aria-selected="false" data-tab="reporting">Reporting</button>
</nav>

<main>
  <!-- ===================== DATA & QA ===================== -->
  <section id="tab-data" role="tabpanel" aria-labelledby="tabbtn-data" class="active">
    <h2>Data &amp; QA</h2>
    <div class="kpis" id="qa-kpis"></div>

    <h2>QA scorecard — scored against the planted-defect ledger</h2>
    <div class="card">
      <table id="qa-scorecard"></table>
      <p class="muted" id="qa-note"></p>
    </div>

    <div class="two">
      <div class="card"><h3>Flags by rule</h3><table id="qa-rules"></table></div>
      <div class="card">
        <h3>Refresh &amp; downloads</h3>
        <p class="muted" id="refresh-note"></p>
        <p class="muted">Static snapshot — no upload endpoint. Regenerate everything with one command:
          <code>./.venv/bin/python scripts/run_all.py</code></p>
        <div class="dl">
          <a href="downloads/QA_Exception_Log.xlsx">QA_Exception_Log.xlsx</a>
          <a class="ghost" href="downloads/bin_records_clean.csv">clean bin records CSV</a>
          <a class="ghost" href="downloads/survey_clean.csv">clean survey CSV</a>
          <a class="ghost" href="data/metrics.json">metrics.json</a>
        </div>
      </div>
    </div>
  </section>

  <!-- ===================== SURVEY ===================== -->
  <section id="tab-survey" role="tabpanel" aria-labelledby="tabbtn-survey">
    <h2>Survey — Resident Recycling &amp; Barriers</h2>
    <div class="collectors" id="collectors"></div>
    <h2>Response profile</h2>
    <div class="kpis" id="survey-kpis"></div>
    <div class="two" style="margin-top:12px">
      <div class="card"><h3>Top resident barriers</h3><div id="barriers"></div></div>
      <div class="card"><h3>FOGO bins reported</h3><div id="fogo"></div>
        <h3 style="margin-top:14px">Signage clarity (1–5, by city)</h3><div id="city-clarity"></div>
      </div>
    </div>
    <div class="card"><h3>Bin-room statements — mean agreement (1 strongly disagree → 5 strongly agree)</h3>
      <table id="matrix"></table></div>
  </section>

  <!-- ===================== REPORTING ===================== -->
  <section id="tab-reporting" role="tabpanel" aria-labelledby="tabbtn-reporting">
    <h2>Reporting</h2>
    <div class="kpis" id="rep-kpis"></div>

    <div class="two" style="margin-top:12px">
      <div class="card"><h3>Contamination rate by stream</h3><div id="stream-bars"></div></div>
      <div class="card"><h3>Melbourne vs Sydney (rates)</h3><table id="city-table"></table></div>
    </div>

    <div class="two">
      <div class="card">
        <h3>Resident clarity ↔ recycling contamination</h3>
        <svg id="scatter" viewBox="0 0 420 290" width="100%" height="290" role="img"
             aria-label="Scatter plot of resident clarity score against recycling contamination rate"></svg>
        <p class="muted" id="linkage-note"></p>
      </div>
      <div class="card">
        <h3>Trust grade mix (A best → D worst)</h3>
        <div id="grades"></div>
        <p class="muted">Grade combines data completeness and QA flags per building:
          A = 0 flag points · B = 1–2 · C = 3–4 · D ≥ 5 (High 3 · Medium 2 · Low 1).</p>
        <h3 style="margin-top:14px">Downloads</h3>
        <div class="dl">
          <a href="downloads/BinSight_Executive_Dashboard.xlsx">BinSight_Executive_Dashboard.xlsx</a>
          <a class="ghost" href="downloads/Council_Brief.pdf">Council_Brief.pdf</a>
          <a class="ghost" href="downloads/BinSight_Executive_Dashboard_Pivot.xlsx">PivotTable workbook (xlsx)</a>
          <a class="ghost" href="data/metrics.json">metrics.json</a>
        </div>
      </div>
    </div>

    <div class="card">
      <h3>Building filter — all <span id="nbld"></span> sites</h3>
      <div class="controls">
        <select id="cityFilter"><option value="">All cities</option><option>Melbourne</option><option>Sydney</option></select>
        <select id="gradeFilter"><option value="">All trust grades</option><option>A</option><option>B</option><option>C</option><option>D</option></select>
        <input id="search" placeholder="Search building or suburb…">
        <span class="muted" id="rowcount"></span>
      </div>
      <div class="tablewrap"><table id="building-table"></table></div>
    </div>
  </section>
</main>

<footer>
  <div id="footer-disclaimer"></div>
</footer>
<script src="app.js"></script>
</body>
</html>
"""

APP_JS = r"""
"use strict";
const fmtPct = v => v == null ? "n/a" : (100 * v).toFixed(1) + "%";
const fmtNum = v => v == null ? "n/a" : Number(v).toLocaleString(undefined, {maximumFractionDigits: 1});
const el = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

function kpi(v, l, n) {
  return `<div class="kpi"><div class="v">${v}</div><div class="l">${l}</div>${n ? `<div class="n">${n}</div>` : ""}</div>`;
}
function bars(target, rows, valueKey, labelKey, maxV, fmt, alt) {
  const mx = maxV || Math.max(...rows.map(r => r[valueKey]), 1);
  el(target).innerHTML = rows.map(r => {
    const w = Math.max(2, 100 * r[valueKey] / mx);
    return `<div class="bar-row"><span class="lbl">${esc(r[labelKey])}</span>
      <span class="bar"><i class="${alt ? "alt" : ""}" style="width:${w.toFixed(1)}%"></i></span>
      <span class="val">${fmt ? fmt(r[valueKey]) : r[valueKey]}</span></div>`;
  }).join("");
}
function table(target, head, rows) {
  el(target).innerHTML =
    `<thead><tr>${head.map(h => `<th class="${h.num ? "num" : ""}">${esc(h.label)}</th>`).join("")}</tr></thead>` +
    `<tbody>${rows.map(r => `<tr>${r.map((c, i) => `<td class="${head[i].num ? "num" : ""}">${c}</td>`).join("")}</tr>`).join("")}</tbody>`;
}

async function boot() {
  const m = await (await fetch("data/metrics.json")).json();
  { const nb = document.getElementById("nbld"); if (nb) nb.textContent = m.counts.buildings; }
  el("subtitle").textContent = `Multi-unit waste audit & resident survey · ${m.counts.buildings} apartment buildings · Melbourne & Sydney`;
  const sha12 = m.meta.sha256.slice(0, 12);
  const qa = m.qa, ov = m.overall, cs = m.city_stats;

  el("stamp").textContent = `refreshed ${m.meta.generated_at.slice(0, 10)} · sha ${sha12} · seed ${m.meta.seed}`;
  el("footer-disclaimer").innerHTML =
    `BinSight · metrics.json sha256 <code>${m.meta.sha256}</code> · ` +
    `generated ${esc(m.meta.generated_at)} · seed <code>${m.meta.seed}</code>`;

  /* ---------- tabs ---------- */
  const btns = [...document.querySelectorAll('nav button[role="tab"]')];
  const pick = name => {
    btns.forEach(b => {
      const on = b.dataset.tab === name;
      b.setAttribute("aria-selected", on ? "true" : "false");
      el("tab-" + b.dataset.tab).classList.toggle("active", on);
    });
    history.replaceState(null, "", "#" + name);
  };
  btns.forEach(b => b.addEventListener("click", () => pick(b.dataset.tab)));
  if (location.hash.length > 1) pick(location.hash.slice(1));
  window.addEventListener("keydown", e => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const i = btns.findIndex(b => b.getAttribute("aria-selected") === "true");
    const j = (i + (e.key === "ArrowRight" ? 1 : btns.length - 1)) % btns.length;
    btns[j].focus(); pick(btns[j].dataset.tab);
  });

  /* ---------- DATA & QA ---------- */
  el("qa-kpis").innerHTML = [
    kpi(`${m.counts.buildings}/${m.counts.buildings}`, "buildings audited", `${m.counts.buildings_melbourne} Melbourne · ${m.counts.buildings_sydney} Sydney`),
    kpi(fmtNum(m.counts.bin_records_clean), "bin records after cleaning", `${m.counts.bin_records_raw} raw`),
    kpi(fmtNum(qa.exception_rows), "records flagged", `${m.counts.bin_records_passed} bin rows passed · ${m.counts.survey_responses_passed} survey rows passed`),
    kpi(`${qa.caught.total}/${qa.planted.total}`, "planted defects caught", `recall ${fmtPct(qa.recall.total)}`),
    kpi(String(qa.false_positives), "false positives", `precision ${fmtPct(qa.precision)}`),
  ].join("");

  const rowsBySrc = {audit: 18, survey: 29};
  table("qa-scorecard",
    [{label: "Source"}, {label: "Planted", num: true}, {label: "Caught", num: true}, {label: "Missed", num: true},
     {label: "Recall", num: true}, {label: "Exception rows", num: true}, {label: "False positives", num: true}],
    [
      ["audit (Fulcrum)", qa.planted.audit, qa.caught.audit, qa.planted.audit - qa.caught.audit, fmtPct(qa.recall.audit), rowsBySrc.audit, 0],
      ["survey (demo responses)", qa.planted.survey, qa.caught.survey, qa.planted.survey - qa.caught.survey, fmtPct(qa.recall.survey), rowsBySrc.survey, 0],
      ["<b>TOTAL</b>", `<b>${qa.planted.total}</b>`, `<b>${qa.caught.total}</b>`, `<b>${qa.planted.total - qa.caught.total}</b>`, `<b>${fmtPct(qa.recall.total)}</b>`, `<b>${qa.exception_rows}</b>`, `<b>${qa.false_positives}</b>`],
    ]);
  el("qa-note").textContent =
    `${qa.exception_rows} exception rows = ${qa.planted.total} active planted defects + 3 R-04 duplicate pairs (both copies flagged). ` +
    `${qa.resolved_since_batch1 || 0} defect resolved since batch 1. R-11 is a guard rule with no planted rows. Ground truth: data/defect_manifest.csv.`;

  table("qa-rules", [{label: "Rule"}, {label: "What it catches"}, {label: "Severity"}, {label: "Flags", num: true}],
    qa.rules.map(r => [r.rule_id, esc(r.label), r.severity, r.count]));
  el("refresh-note").textContent =
    `Static snapshot refreshed ${m.meta.generated_at} · sha ${sha12} · seed ${m.meta.seed}. ` +
    `Route for the next refresh: re-run the pipeline, redeploy.`;

  /* ---------- SURVEY ---------- */
  const cols = m.meta.sources.collectors || [];
  el("collectors").innerHTML = cols.map(c => `
    <div class="card collector">
      <h3 style="margin:0 0 4px;text-transform:none;letter-spacing:0;color:var(--navy);font-size:15px">${esc(c.name)}</h3>
      <div class="muted">SurveyMonkey web link · collector ${esc(c.id)} · status ${esc(c.status || "open")}</div>
      ${c.url ? `<div style="margin-top:6px"><a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.url)}</a></div>` : ""}
    </div>`).join("");

  const linked = m.counts.survey_responses_linked;
  el("survey-kpis").innerHTML = [
    kpi(fmtNum(m.counts.survey_responses_clean), "responses in dataset", "demo responses · modelled on the bulk shape"),
    kpi(`${fmtNum(linked)}/${m.counts.survey_responses_raw}`, "linked to a building", `${m.counts.survey_responses_raw - linked} blank building_id (R-06)`),
    kpi(fmtNum(cs.Melbourne.responses), "Melbourne responses", "linked to the MEL collector"),
    kpi(fmtNum(cs.Sydney.responses), "Sydney responses", "linked to the SYD collector"),
    kpi(String(qa.rules.find(r => r.rule_id === "R-10").count), "conditional-path anomalies", "Q3=No but Q4 answered (R-10)"),
  ].join("");

  bars("barriers", m.barriers, "count", "barrier", null, v => v, true);

  const fogo = ["Yes", "No", "Not sure"].map(k => ({k, v: m.fogo[k] || 0}));
  bars("fogo", fogo, "v", "k", null, v => v);

  el("city-clarity").innerHTML = ["Melbourne", "Sydney"].map(c =>
    `<div class="bar-row"><span class="lbl">${c}</span>
      <span class="bar"><i style="width:${(cs[c].sentiment_clarity / 5 * 100).toFixed(0)}%"></i></span>
      <span class="val">${cs[c].sentiment_clarity.toFixed(2)}</span></div>`).join("");

  table("matrix", [{label: "Statement"}, {label: "Mean (1–5)", num: true}, {label: "n", num: true}],
    m.matrix.map(r => [esc(r.statement), r.mean.toFixed(2), r.n]));

  /* ---------- REPORTING ---------- */
  el("rep-kpis").innerHTML = [
    kpi(fmtPct(ov.diversion_rate), "landfill diversion rate", "1 − landfill kg / total kg (mass)"),
    kpi(fmtPct(ov.contamination_rate), "overall contamination rate", "contaminated bins / bins"),
    kpi(fmtPct(ov.recycling_contamination_rate), "recycling contamination rate", "contaminated Recycling bins / Recycling bins"),
    kpi(fmtNum(ov.total_kg), "kg of clean bin mass", `landfill ${fmtNum(ov.landfill_kg)} kg`),
    kpi(String(m.buildings.filter(b => b.flag_count > 0).length), "buildings with QA flags", "see Data & QA"),
  ].join("");

  bars("stream-bars", m.stream_stats, "contamination_rate", "stream", null, fmtPct);

  table("city-table",
    [{label: "Metric", num: false}, {label: "Melbourne", num: true}, {label: "Sydney", num: true}],
    [
      ["Buildings", cs.Melbourne.buildings, cs.Sydney.buildings],
      ["Bin records", cs.Melbourne.bin_records, cs.Sydney.bin_records],
      ["Diversion rate", fmtPct(cs.Melbourne.diversion_rate), fmtPct(cs.Sydney.diversion_rate)],
      ["Overall contamination", fmtPct(cs.Melbourne.contamination_rate), fmtPct(cs.Sydney.contamination_rate)],
      ["Recycling contamination", fmtPct(cs.Melbourne.recycling_contamination_rate), fmtPct(cs.Sydney.recycling_contamination_rate)],
      ["Resident clarity (1–5)", cs.Melbourne.sentiment_clarity.toFixed(2), cs.Sydney.sentiment_clarity.toFixed(2)],
      ["Residents reporting FOGO bins", fmtPct(cs.Melbourne.fogo_bin_yes_share), fmtPct(cs.Sydney.fogo_bin_yes_share)],
      ["Top barrier", esc(cs.Melbourne.top_barrier), esc(cs.Sydney.top_barrier)],
    ]);

  /* trust grades */
  const gmax = Math.max(...Object.values(m.trust_grades), 1);
  el("grades").innerHTML = ["A", "B", "C", "D"].map(g =>
    `<div class="bar-row"><span class="lbl">Grade ${g}</span>
      <span class="bar"><i class="${g === "A" ? "" : "alt"}" style="width:${Math.max(2, 100 * m.trust_grades[g] / gmax).toFixed(0)}%"></i></span>
      <span class="val">${m.trust_grades[g]}</span></div>`).join("");

  /* scatter */
  const pts = m.buildings.filter(b => b.sentiment_clarity != null && b.recycling_contamination_rate != null);
  const W = 420, H = 290, P = 38, TOP = 46;   // TOP leaves room for the legend above the plot area
  const xmin = 1, xmax = 5, ymin = 0, ymax = 100;
  const X = v => P + (v - xmin) / (xmax - xmin) * (W - P - 12);
  const Y = v => H - P - (v - ymin) / (ymax - ymin) * (H - P - TOP);
  let svg = `<line x1="${P}" y1="${Y(0)}" x2="${W - 12}" y2="${Y(0)}" stroke="#c9d1dd"/>
    <line x1="${P}" y1="${Y(0)}" x2="${P}" y2="${Y(100)}" stroke="#c9d1dd"/>
    <text x="${W / 2}" y="${H - 6}" text-anchor="middle" font-size="10" fill="#5b6474">Resident clarity score (1–5)</text>
    <text x="12" y="${H / 2}" text-anchor="middle" font-size="10" fill="#5b6474" transform="rotate(-90 12 ${H / 2})">Recycling contamination %</text>`;
  for (const v of [0, 25, 50, 75, 100]) {
    svg += `<text x="${P - 6}" y="${Y(v) + 3}" text-anchor="end" font-size="9" fill="#5b6474">${v}</text>
      <line x1="${P}" y1="${Y(v)}" x2="${W - 12}" y2="${Y(v)}" stroke="#eef1f6"/>`;
  }
  for (const v of [1, 2, 3, 4, 5]) {
    svg += `<text x="${X(v)}" y="${H - P + 14}" text-anchor="middle" font-size="9" fill="#5b6474">${v}</text>`;
  }
  svg += pts.map(b => {
    const c = b.city === "Melbourne" ? "#2f6b4f" : "#3d5a9e";
    return `<circle cx="${X(b.sentiment_clarity).toFixed(1)}" cy="${Y(b.recycling_contamination_rate * 100).toFixed(1)}" r="4"
      fill="${c}" fill-opacity="0.75"><title>${esc(b.building_id)} · ${b.city} · clarity ${b.sentiment_clarity} · recycling contamination ${Math.round(b.recycling_contamination_rate * 100)}%</title></circle>`;
  }).join("");
  svg += `<circle cx="${W - 150}" cy="14" r="4" fill="#2f6b4f"/><text x="${W - 142}" y="18" font-size="10" fill="#5b6474">Melbourne</text>
          <circle cx="${W - 66}" cy="14" r="4" fill="#3d5a9e"/><text x="${W - 58}" y="18" font-size="10" fill="#5b6474">Sydney</text>`;
  el("scatter").innerHTML = svg;
  const qg = m.linkage.quartile_gap;
  el("linkage-note").textContent =
    `ρ = ${m.linkage.rho} · permutation p = ${m.linkage.p_perm} · n = ${m.linkage.n}. Lowest-clarity quartile mean recycling ` +
    `contamination ${fmtPct(qg.low_clarity_mean)} vs ${fmtPct(qg.high_clarity_mean)} in the highest-clarity quartile (${qg.ratio}×). ` +
    `Demo dataset: the relationship is designed into the data, not an empirical finding.`;

  /* building table + filters */
  const b = [...m.buildings].sort((a, c) =>
    (c.recycling_contamination_rate ?? -1) - (a.recycling_contamination_rate ?? -1) || a.building_id.localeCompare(c.building_id));
  const draw = () => {
    const city = el("cityFilter").value, grade = el("gradeFilter").value, q = el("search").value.trim().toLowerCase();
    const rows = b.filter(r => (!city || r.city === city) && (!grade || r.trust_grade === grade) &&
      (!q || (r.building_id + " " + (r.suburb || "")).toLowerCase().includes(q)));
    el("rowcount").textContent = `${rows.length} of ${m.counts.buildings} buildings · ranked worst → best by recycling contamination`;
    table("building-table",
      [{label: "#"}, {label: "Building"}, {label: "City"}, {label: "Suburb"},
       {label: "Recycling contam.", num: true}, {label: "Overall contam.", num: true}, {label: "Diversion", num: true},
       {label: "Trust grade"}, {label: "Flags", num: true}, {label: "Responses", num: true}, {label: "Clarity (1–5)", num: true}],
      rows.map((r, i) => [
        i + 1, esc(r.building_id), r.city, esc(r.suburb || ""),
        fmtPct(r.recycling_contamination_rate), fmtPct(r.contamination_rate), fmtPct(r.diversion_rate),
        `<span class="pill ${r.trust_grade === "A" ? "" : "warn"}">${r.trust_grade}</span>`,
        r.flag_count, r.responses, r.sentiment_clarity == null ? "n/a" : r.sentiment_clarity.toFixed(2),
      ]));
  };
  ["cityFilter", "gradeFilter", "search"].forEach(id => el(id).addEventListener("input", draw));
  draw();
}
boot().catch(err => {
  document.getElementById("stamp").textContent = "failed to load metrics.json";
  console.error(err);
});
"""


def build_portal(m: dict) -> None:
    PORTAL.mkdir(exist_ok=True)
    DL.mkdir(exist_ok=True)
    (PORTAL / "index.html").write_text(HTML)
    (PORTAL / "styles.css").write_text(STYLES)
    (PORTAL / "app.js").write_text(APP_JS)
    (PORTAL / "data").mkdir(exist_ok=True)
    (PORTAL / "data" / "metrics.json").write_text(json.dumps(m, indent=1))

    # copies for one-click download from the static site
    for src, name in [
        (OUT / "QA_Exception_Log.xlsx", "QA_Exception_Log.xlsx"),
        (OUT / "BinSight_Executive_Dashboard.xlsx", "BinSight_Executive_Dashboard.xlsx"),
        (OUT / "BinSight_Executive_Dashboard_Pivot.xlsx", "BinSight_Executive_Dashboard_Pivot.xlsx"),
        (CLEAN / "bin_records_clean.csv", "bin_records_clean.csv"),
        (CLEAN / "survey_clean.csv", "survey_clean.csv"),
        (CLEAN / "exceptions.csv", "exceptions.csv"),
        (CLEAN / "building_scores.csv", "building_scores.csv"),
    ]:
        if src.exists():
            shutil.copy2(src, DL / name)


def build_brief(m: dict) -> None:
    html = brief_html(m)
    hp = OUT / "council_brief.html"
    hp.write_text(html)
    pdf = OUT / "Council_Brief.pdf"
    chrome = find_chrome()
    if chrome:
        r = subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            f"--print-to-pdf={pdf}", hp.as_uri()],
                           capture_output=True, text=True)
        print("chrome pdf rc:", r.returncode, r.stderr.strip()[:120])
    else:
        print("Chrome not found — brief HTML written, PDF skipped")
    if pdf.exists():
        shutil.copy2(pdf, DL / "Council_Brief.pdf")


def main():
    m = json.loads((OUT / "metrics.json").read_text())
    build_portal(m)
    build_brief(m)
    print("portal:", sorted(p.name for p in PORTAL.iterdir()))
    print("downloads:", sorted(p.name for p in DL.iterdir()))
    print("brief:", (OUT / "Council_Brief.pdf").exists(), (OUT / "Council_Brief.pdf").stat().st_size if (OUT / "Council_Brief.pdf").exists() else 0)


if __name__ == "__main__":
    main()
