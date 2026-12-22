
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
