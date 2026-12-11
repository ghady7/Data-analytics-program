/* DataCraft 7-Day Data Analytics Mastery — Frontend App */

const state = {
  curriculum: null,
  summary: null,
  settings: { strict_no_paste: false, theme: "dark" },
  openDays: new Set([1]),
  view: "dashboard", // dashboard | brief | challenge | test_brief | test_active | test_results
  activeDay: 1,
  activeChallenge: null,
  activeTest: null,
  testAnswers: {},
  testQuestionIdx: 0,
  testRemainingSec: 0,
  testStartedAt: 0,
  testTimerHandle: null,
  testLastResult: null,
  schemaCache: null,
  cheatsheetCache: null,
  csActiveTool: "sql",
  daxSlicers: {},
  daxGroupBy: "category",
  draftTimer: null,
};

const $ = (sel) => document.querySelector(sel);

function esc(val) {
  if (val === null || val === undefined) return "";
  return String(val)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatTextMd(text) {
  if (!text) return "";
  const lines = esc(text).split("\n");
  return lines
    .map((line) =>
      line
        .replace(/`([^`]+)`/g, "<code>$1</code>")
        .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    )
    .join("<br />");
}

function colLetters(idx1) {
  let n = idx1;
  let res = "";
  while (n > 0) {
    const rem = (n - 1) % 26;
    n = Math.floor((n - 1) / 26);
    res = String.fromCharCode(65 + rem) + res;
  }
  return res;
}

async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `HTTP ${res.status}`);
  }
  return res.json();
}

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme || "dark");
  state.settings.theme = theme || "dark";
}

function applyNoPasteUI() {
  const btn = $("#btn-nopaste");
  const on = Boolean(state.settings.strict_no_paste);
  btn.setAttribute("aria-pressed", on ? "true" : "false");
  $("#val-nopaste").textContent = on ? "ON" : "OFF";
}

function updateTopMetrics() {
  const s = state.summary;
  if (!s) return;
  $("#val-progress").textContent = `${s.completed_challenges} / ${s.total_challenges}`;
  $("#val-independence").textContent = `${s.independence_score}%`;
}

function updateExamLockUI() {
  const locked = state.view === "test_active";
  const csBtn = $("#btn-cheatsheet");
  csBtn.disabled = locked;
  csBtn.textContent = locked ? "Cheat Sheet (Locked)" : "Quick Cheat Sheet";
  $("#pill-timer").classList.toggle("hidden", !locked);
}

function renderSidebar() {
  const nav = $("#roadmap-nav");
  if (!state.curriculum) return;
  $("#nav-dashboard").classList.toggle("active", state.view === "dashboard");

  nav.innerHTML = state.curriculum.days
    .map((day) => {
      const isOpen = state.openDays.has(day.day);
      const done = day.challenges.filter((c) => c.status === "completed").length;
      const total = day.challenges.length;

      const itemsHtml = [
        `<button class="nav-item ${state.view === "brief" && state.activeDay === day.day ? "active" : ""}" data-action="open-brief" data-day="${day.day}" type="button">
           <span class="tool-badge tool-test">INFO</span>
           <span class="nav-item-title">Day ${day.day} Revision Brief</span>
         </button>`,
        ...day.challenges.map((ch) => {
          const isAct = state.view === "challenge" && state.activeChallenge?.id === ch.id;
          let dot = `<span class="status-dot status-todo" title="Not completed">○</span>`;
          if (ch.status === "completed") {
            if (ch.best_independence === "solo") {
              dot = `<span class="status-dot status-solo" title="Solved Solo!">★</span>`;
            } else if (ch.best_independence === "solution") {
              dot = `<span class="status-dot status-sol" title="Solution Viewed">✓</span>`;
            } else {
              dot = `<span class="status-dot status-hint" title="Solved with Hints">✓</span>`;
            }
          }
          return `<button class="nav-item ${isAct ? "active" : ""}" data-action="open-challenge" data-id="${esc(ch.id)}" type="button">
            <span class="tool-badge tool-${esc(ch.tool)}">${esc(ch.tool === "python" ? "PY" : ch.tool === "excel" ? "XLS" : ch.tool.toUpperCase())}</span>
            <span class="nav-item-title">${esc(ch.title)}</span>
            ${dot}
          </button>`;
        }),
        day.test
          ? `<button class="nav-item ${state.activeTest?.id === day.test.id && state.view.startsWith("test") ? "active" : ""}" data-action="open-test" data-test-id="${esc(day.test.id)}" type="button">
               <span class="tool-badge tool-test">TEST</span>
               <span class="nav-item-title">${esc(day.test.title)}</span>
               <span class="day-count">${day.test.best_score_pct != null ? `${day.test.best_score_pct}%` : `${day.test.duration_mins}m`}</span>
             </button>`
          : "",
      ].join("");

      return `
        <div class="day-group ${isOpen ? "open" : ""}">
          <button class="day-header" data-action="toggle-day" data-day="${day.day}" type="button">
            <div class="day-title-wrap">
              <span class="day-kicker">Day ${day.day}</span>
              <strong>${esc(day.title)}</strong>
            </div>
            <span class="day-count">${total > 0 ? `${done}/${total}` : "Exam"}</span>
          </button>
          <div class="day-items">${itemsHtml}</div>
        </div>
      `;
    })
    .join("");
}

function findNextChallenge() {
  for (const d of state.curriculum.days) {
    for (const ch of d.challenges) {
      if (ch.status !== "completed") return ch;
    }
  }
  return state.curriculum.days[0]?.challenges[0] || null;
}

function renderDashboard() {
  state.view = "dashboard";
  updateExamLockUI();
  renderSidebar();
  const s = state.summary;
  const nextCh = findNextChallenge();

  const toolCards = ["sql", "python", "excel", "dax"]
    .map((t) => {
      const m = s.by_tool[t];
      const pct = m.total > 0 ? Math.round((m.completed / m.total) * 100) : 0;
      return `
        <div class="stat-card">
          <div class="stat-card-top">
            <span class="tool-badge tool-${t}">${t.toUpperCase()}</span>
            <span class="muted">${m.solo} solo</span>
          </div>
          <div class="stat-big">${m.completed} / ${m.total}</div>
          <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
        </div>
      `;
    })
    .join("");

  const dayCards = state.curriculum.days
    .map((d) => {
      const done = d.challenges.filter((c) => c.status === "completed").length;
      const total = d.challenges.length;
      const firstId = d.challenges[0]?.id;
      return `
        <div class="day-card">
          <div>
            <div class="meta-row">
              <span class="day-kicker">Day ${d.day}</span>
              <span class="chip">${esc(d.estimated_hours)}</span>
              ${total > 0 ? `<span class="chip">${done}/${total} drills</span>` : `<span class="chip">Final Exam</span>`}
            </div>
            <h3>${esc(d.title)}</h3>
            <p>${esc(d.subtitle)}</p>
          </div>
          <div class="day-card-actions">
            <button class="btn btn-sm btn-secondary" data-action="open-brief" data-day="${d.day}" type="button">Revision Brief</button>
            ${firstId ? `<button class="btn btn-sm btn-primary" data-action="open-challenge" data-id="${esc(firstId)}" type="button">Practice Drills</button>` : ""}
            ${d.test ? `<button class="btn btn-sm btn-ghost" data-action="open-test" data-test-id="${esc(d.test.id)}" type="button">Timed Test</button>` : ""}
          </div>
        </div>
      `;
    })
    .join("");

  const historyRows = (s.test_attempts || [])
    .slice(0, 8)
    .map(
      (a) => `
      <tr>
        <td>${esc(a.test_id)}</td>
        <td><strong>${a.score_pct}%</strong> (${a.passed_count}/${a.total_count})</td>
        <td>${Math.floor(a.duration_sec / 60)}m ${a.duration_sec % 60}s</td>
        <td class="muted">${esc(a.completed_at.slice(0, 16).replace("T", " "))}</td>
      </tr>
    `
    )
    .join("");

  $("#main-content").innerHTML = `
    <div class="hero-card">
      <div>
        <h1>7-Day Beyond-Beginner Analytics Mastery</h1>
        <p>Build true coding independence across <strong>SQL, Python, Excel, and DAX</strong> on the unified NovaCart star schema. Earn <strong>Solo ★</strong> badges by solving drills without hints.</p>
      </div>
      <div>
        ${nextCh
          ? `<button class="btn btn-primary" data-action="open-challenge" data-id="${esc(nextCh.id)}" type="button">Continue: Day ${nextCh.day} — ${esc(nextCh.title)}</button>`
          : `<button class="btn btn-primary" data-action="open-test" data-test-id="day7_final_exam" type="button">Launch Day 7 Final Exam</button>`}
      </div>
    </div>

    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-card-top">
          <strong>Independence Score</strong>
          <span class="chip">${s.solo_count} solo / ${s.completed_challenges} solved</span>
        </div>
        <div class="stat-big" style="color:var(--green)">${s.independence_score}%</div>
        <div class="progress-track"><div class="progress-fill" style="width:${s.independence_score}%;background:var(--green)"></div></div>
      </div>
      ${toolCards}
    </div>

    <h2 style="margin:0 0 12px 0">7-Day Roadmap</h2>
    <div class="days-grid">${dayCards}</div>

    ${
      historyRows
        ? `<div class="brief-section">
             <h3>Recent Closed-Book Test Attempts</h3>
             <div class="table-scroll">
               <table class="data-table">
                 <thead><tr><th>Test</th><th>Score</th><th>Duration</th><th>Completed (UTC)</th></tr></thead>
                 <tbody>${historyRows}</tbody>
               </table>
             </div>
           </div>`
        : ""
    }
  `;
}

function renderDayBrief(dayNum) {
  if (!confirmLeaveActiveExam()) return;
  const day = state.curriculum.days.find((d) => d.day === dayNum);
  if (!day) return;
  state.view = "brief";
  state.activeDay = dayNum;
  state.openDays.add(dayNum);
  updateExamLockUI();
  renderSidebar();

  const b = day.revision_brief;
  const firstId = day.challenges[0]?.id;
  $("#main-content").innerHTML = `
    <div class="brief-wrap">
      <div class="meta-row">
        <span class="day-kicker">Day ${day.day} Revision Brief</span>
        <span class="chip">${esc(day.estimated_hours)}</span>
        ${day.focus_tools.map((t) => `<span class="tool-badge tool-${t}">${t.toUpperCase()}</span>`).join("")}
      </div>
      <h1 style="margin:6px 0 14px 0">${esc(day.title)}</h1>

      <div class="brief-section">
        <h3>Overview</h3>
        <p>${esc(b.overview)}</p>
      </div>

      <div class="brief-section">
        <h3>Key Beyond-Beginner Concepts</h3>
        <ul class="brief-list">${b.key_concepts.map((c) => `<li>${formatTextMd(c)}</li>`).join("")}</ul>
      </div>

      <div class="brief-section">
        <h3>Common Traps to Avoid</h3>
        <ul class="brief-list">${b.common_traps.map((c) => `<li>${formatTextMd(c)}</li>`).join("")}</ul>
      </div>

      <div style="display:flex;gap:10px;flex-wrap:wrap">
        ${firstId ? `<button class="btn btn-primary" data-action="open-challenge" data-id="${esc(firstId)}" type="button">Start Day ${day.day} Drills</button>` : ""}
        ${day.test ? `<button class="btn btn-secondary" data-action="open-test" data-test-id="${esc(day.test.id)}" type="button">Open ${esc(day.test.title)}</button>` : ""}
      </div>
    </div>
  `;
}

async function openChallenge(challengeId) {
  if (!confirmLeaveActiveExam()) return;
  const ch = await api(`/api/challenge/${encodeURIComponent(challengeId)}`);
  state.view = "challenge";
  state.activeChallenge = ch;
  state.activeDay = ch.day;
  state.openDays.add(ch.day);
  if (ch.tool === "dax" && ch.dax_meta) {
    state.daxGroupBy = ch.dax_meta.primary_group_by || "category";
    state.daxSlicers = JSON.parse(JSON.stringify(ch.dax_meta.primary_slicers || {}));
  }
  updateExamLockUI();
  renderSidebar();
  renderChallengeWorkbench();
}

function renderHintsHtml(ch) {
  const titles = [
    "Hint 1 — Concept Clue",
    "Hint 2 — Code Skeleton",
    "Hint 3 — Full Solution (Breaks Solo Badge)",
  ];
  return ch.hints
    .map((h, idx) => {
      const tier = h.tier;
      return `
        <div class="hint-card">
          <div class="hint-head">
            <span>${titles[idx]}</span>
            ${h.unlocked ? `<span class="chip">Unlocked</span>` : `<button class="btn btn-sm" data-action="unlock-hint" data-tier="${tier}" type="button">Reveal Hint ${tier}</button>`}
          </div>
          ${h.unlocked ? `<div class="hint-body"><pre>${esc(h.text)}</pre></div>` : ""}
        </div>
      `;
    })
    .join("");
}

function renderExcelGridTable(grid, activeTargets = [], cellResults = []) {
  if (!grid || !grid.length) return `<p class="muted">Empty worksheet</p>`;
  const maxCols = Math.max(...grid.map((r) => r.length));
  const targetSet = new Set(activeTargets);
  const resMap = {};
  for (const cr of cellResults) {
    resMap[cr.cell] = cr;
  }

  let hdr = `<tr><th></th>`;
  for (let c = 1; c <= maxCols; c++) {
    hdr += `<th>${colLetters(c)}</th>`;
  }
  hdr += `</tr>`;

  const body = grid
    .map((row, rIdx) => {
      const rNum = rIdx + 1;
      let tds = `<td class="row-hdr">${rNum}</td>`;
      for (let c = 1; c <= maxCols; c++) {
        const ref = `${colLetters(c)}${rNum}`;
        const val = row[c - 1];
        const cr = resMap[ref];
        let cls = "";
        if (cr) {
          if (cr.match === true && cr.expected !== null) cls = "cell-pass";
          else if (cr.match === false && cr.expected !== null) cls = "cell-fail";
          else if (targetSet.has(ref)) cls = "cell-target";
        } else if (targetSet.has(ref)) {
          cls = "cell-target";
        }
        tds += `<td class="${cls}" title="${ref}">${val === null || val === undefined ? "" : esc(val)}</td>`;
      }
      return `<tr>${tds}</tr>`;
    })
    .join("");

  return `<table class="excel-grid"><thead>${hdr}</thead><tbody>${body}</tbody></table>`;
}

function renderDataTable(columns, rows, rowCount = null, truncated = false) {
  if (!columns || !columns.length) {
    return `<p class="muted">No tabular rows returned.</p>`;
  }
  const ths = columns.map((c) => `<th>${esc(c)}</th>`).join("");
  const trs = rows
    .map(
      (r) =>
        `<tr>${r.map((v) => `<td>${v === null || v === undefined ? `<span class="muted">NULL</span>` : esc(v)}</td>`).join("")}</tr>`
    )
    .join("");
  const meta = rowCount !== null ? `<div class="muted" style="font-size:12px;margin-bottom:6px">${rowCount} row(s)${truncated ? ` (showing first ${rows.length})` : ""}</div>` : "";
  return `${meta}<div class="table-scroll"><table class="data-table"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`;
}

function renderDaxSlicersHtml(groupBy, slicers) {
  const slicerDefs = [
    { key: "year", label: "Year", opts: [2023, 2024, 2025] },
    { key: "region", label: "Region", opts: ["North", "South", "East", "West"] },
    { key: "category", label: "Category", opts: ["Electronics", "Home & Kitchen", "Apparel", "Sports", "Office"] },
    { key: "segment", label: "Segment", opts: ["Consumer", "Corporate", "Enterprise"] },
  ];
  const groupOpts = ["category", "region", "segment", "year", "year_month", "channel"];

  return `
    <div class="slicers-bar">
      <div class="slicer-row">
        <span class="slicer-label">Group By:</span>
        <select id="dax-groupby" class="input" style="width:auto;padding:4px 8px">
          ${groupOpts.map((g) => `<option value="${g}" ${groupBy === g ? "selected" : ""}>${g}</option>`).join("")}
        </select>
        <button id="dax-clear-slicers" class="btn btn-sm btn-ghost" type="button">Clear Slicers</button>
      </div>
      ${slicerDefs
        .map((sd) => {
          const active = new Set((slicers[sd.key] || []).map(String));
          return `
            <div class="slicer-row">
              <span class="slicer-label">${sd.label}:</span>
              ${sd.opts
                .map(
                  (opt) =>
                    `<button class="slicer-chip ${active.has(String(opt)) ? "selected" : ""}" data-slicer="${sd.key}" data-val="${esc(opt)}" type="button">${esc(opt)}</button>`
                )
                .join("")}
            </div>
          `;
        })
        .join("")}
    </div>
  `;
}

function renderDaxPivotHtml(pivot) {
  if (!pivot || !pivot.ok) {
    return `<p class="muted">${esc(pivot?.error || "Click 'Run on Pivot' to evaluate your DAX measure.")}</p>`;
  }
  const rowsHtml = pivot.rows
    .map(
      (r) =>
        `<tr><td>${esc(r.label)}</td><td>${r.value === null || r.value === undefined ? `<span class="muted">BLANK</span>` : esc(r.value)}</td></tr>`
    )
    .join("");
  const gt = pivot.grand_total === null || pivot.grand_total === undefined ? `<span class="muted">BLANK</span>` : esc(pivot.grand_total);
  return `
    <div class="table-scroll">
      <table class="data-table">
        <thead><tr><th>${esc(pivot.group_by)}</th><th>Measure Value</th></tr></thead>
        <tbody>
          ${rowsHtml}
          <tr class="grand-total-row"><td>Grand Total</td><td>${gt}</td></tr>
        </tbody>
      </table>
    </div>
  `;
}

function renderChallengeWorkbench() {
  const ch = state.activeChallenge;
  const rec = ch.progress;
  let statusBadge = `<span class="chip">Not Solved</span>`;
  if (rec.status === "completed") {
    statusBadge =
      rec.best_independence === "solo"
        ? `<span class="chip" style="border-color:var(--green);color:var(--green)">★ Solved Solo</span>`
        : `<span class="chip" style="border-color:var(--accent);color:var(--accent)">✓ Completed (${esc(rec.best_independence)})</span>`;
  }

  let rightPane = "";
  if (ch.tool === "sql" || ch.tool === "python") {
    rightPane = `
      <div class="editor-toolbar">
        <div class="toolbar-group">
          <button id="btn-run" class="btn btn-secondary" type="button">Run (Ctrl+Enter)</button>
          <button id="btn-submit" class="btn btn-primary" type="button">Submit &amp; Grade (Ctrl+Shift+Enter)</button>
        </div>
        <div class="toolbar-group">
          <button id="btn-reset-code" class="btn btn-sm btn-ghost" type="button">Reset Starter</button>
        </div>
      </div>
      <div class="code-wrap">
        <textarea id="code-editor" class="code-editor" spellcheck="false">${esc(ch.saved_code)}</textarea>
      </div>
      <div id="output-area" class="output-area">
        <div class="feedback-banner fb-info">Write your ${ch.tool.toUpperCase()} code above and press <strong>Run</strong> or <strong>Submit &amp; Grade</strong>.</div>
      </div>
    `;
  } else if (ch.tool === "excel") {
    const em = ch.excel_meta;
    const sheetNames = Object.keys(em.sheets);
    rightPane = `
      <div class="editor-toolbar">
        <div class="toolbar-group">
          <span class="chip">Target: ${esc(em.anchor_cell)}${em.mode === "cells" && em.target_cells.length > 1 ? `..${esc(em.target_cells[em.target_cells.length - 1])}` : ` (${esc(em.mode)})`}</span>
        </div>
        <div class="toolbar-group">
          <button id="btn-run-excel" class="btn btn-secondary" type="button">Evaluate Grid</button>
          <button id="btn-submit-excel" class="btn btn-primary" type="button">Submit &amp; Grade</button>
          <button id="btn-reset-excel" class="btn btn-sm btn-ghost" type="button">Reset</button>
        </div>
      </div>
      <div class="formula-bar">
        <span class="fx-badge">fx</span>
        <input id="excel-formula" class="input formula-input" type="text" value="${esc(ch.saved_code)}" spellcheck="false" placeholder="=SUMIFS(...)" />
      </div>
      <div style="padding:8px 14px 0;display:flex;gap:6px" id="excel-sheet-tabs">
        ${sheetNames
          .map(
            (s) =>
              `<button class="btn btn-sm ${s === em.active_sheet ? "btn-primary" : "btn-ghost"}" data-sheet="${esc(s)}" type="button">${esc(s)}</button>`
          )
          .join("")}
      </div>
      <div id="excel-grid-wrap" class="excel-grid-wrap">
        ${renderExcelGridTable(em.sheets[em.active_sheet], em.target_cells)}
      </div>
      <div id="output-area" class="output-area" style="flex:0 0 auto;max-height:170px;border-top:1px solid var(--border)">
        <div class="feedback-banner fb-info">Enter an Excel formula in the <code>fx</code> bar and press <strong>Evaluate Grid</strong> or <strong>Submit &amp; Grade</strong>.</div>
      </div>
    `;
  } else if (ch.tool === "dax") {
    rightPane = `
      <div class="editor-toolbar">
        <div class="toolbar-group">
          <button id="btn-run-dax" class="btn btn-secondary" type="button">Run on Pivot (Ctrl+Enter)</button>
          <button id="btn-submit-dax" class="btn btn-primary" type="button">Submit &amp; Grade</button>
        </div>
        <button id="btn-reset-code" class="btn btn-sm btn-ghost" type="button">Reset Starter</button>
      </div>
      <div class="code-wrap" style="flex:0 0 165px;min-height:140px">
        <textarea id="code-editor" class="code-editor" spellcheck="false">${esc(ch.saved_code)}</textarea>
      </div>
      <div id="dax-slicers-container">${renderDaxSlicersHtml(state.daxGroupBy, state.daxSlicers)}</div>
      <div id="output-area" class="output-area">
        <div class="feedback-banner fb-info">Evaluate your DAX measure and toggle slicers to watch Filter Context &amp; Grand Totals recalculate live.</div>
        <div id="dax-pivot-box"></div>
      </div>
    `;
  }

  $("#main-content").innerHTML = `
    <div class="workbench">
      <section class="pane">
        <div class="pane-scroll">
          <div class="meta-row">
            <span class="day-kicker">Day ${ch.day}</span>
            <span class="tool-badge tool-${esc(ch.tool)}">${esc(ch.tool.toUpperCase())}</span>
            <span class="chip">${esc(ch.difficulty)}</span>
            <span class="chip">~${ch.estimated_mins}m</span>
            ${statusBadge}
          </div>
          <h2 style="margin:6px 0 10px 0">${esc(ch.title)}</h2>
          <div class="scenario-box">${formatTextMd(ch.business_scenario)}</div>
          <div class="instructions-box">${formatTextMd(ch.instructions)}</div>

          <div class="hints-box">
            <h4 style="margin:0 0 8px 0">Progressive Hints (3 Tiers)</h4>
            <div id="hints-container">${renderHintsHtml(ch)}</div>
          </div>

          ${
            ch.explanation
              ? `<div class="explanation-box"><strong>Key Takeaway:</strong> ${formatTextMd(ch.explanation)}</div>`
              : `<div id="explanation-slot"></div>`
          }
        </div>
      </section>

      <section class="pane">${rightPane}</section>
    </div>
  `;

  wireWorkbenchEvents();
  if (ch.tool === "dax") {
    runDaxWorkbench(false);
  }
}

function bindEditorBehavior(el, onRun, onSubmit, onDraft) {
  if (!el) return;
  el.addEventListener("paste", (e) => {
    if (state.settings.strict_no_paste) {
      e.preventDefault();
      const out = $("#output-area");
      if (out) {
        out.innerHTML = `<div class="feedback-banner fb-fail">Strict No-Paste Mode is ON! Type your code from memory to build real coding fluency.</div>`;
      }
    }
  });
  el.addEventListener("keydown", (e) => {
    if (e.key === "Tab" && el.tagName === "TEXTAREA") {
      e.preventDefault();
      const s = el.selectionStart;
      const end = el.selectionEnd;
      el.value = el.value.substring(0, s) + "  " + el.value.substring(end);
      el.selectionStart = el.selectionEnd = s + 2;
    } else if (e.key === "Enter" && e.ctrlKey && e.shiftKey && onSubmit) {
      e.preventDefault();
      onSubmit();
    } else if (e.key === "Enter" && (e.ctrlKey || el.tagName === "INPUT") && onRun) {
      e.preventDefault();
      onRun();
    }
  });
  if (onDraft) {
    el.addEventListener("input", () => {
      clearTimeout(state.draftTimer);
      state.draftTimer = setTimeout(() => onDraft(el.value), 600);
    });
  }
}

function wireWorkbenchEvents() {
  const ch = state.activeChallenge;
  if (!ch) return;

  const saveDraft = (val) =>
    api(`/api/challenge/${encodeURIComponent(ch.id)}/draft`, {
      method: "POST",
      body: JSON.stringify({ code: val }),
    }).catch(() => {});

  if (ch.tool === "sql" || ch.tool === "python") {
    const ed = $("#code-editor");
    const runFn = () => runCodeChallenge(false);
    const subFn = () => runCodeChallenge(true);
    bindEditorBehavior(ed, runFn, subFn, saveDraft);
    $("#btn-run").onclick = runFn;
    $("#btn-submit").onclick = subFn;
    $("#btn-reset-code").onclick = () => {
      ed.value = ch.starter_code;
      saveDraft(ed.value);
    };
  } else if (ch.tool === "excel") {
    const inp = $("#excel-formula");
    const runFn = () => runExcelChallenge(false);
    const subFn = () => runExcelChallenge(true);
    bindEditorBehavior(inp, runFn, subFn, saveDraft);
    $("#btn-run-excel").onclick = runFn;
    $("#btn-submit-excel").onclick = subFn;
    $("#btn-reset-excel").onclick = () => {
      inp.value = ch.starter_code;
      saveDraft(inp.value);
    };
    $("#excel-sheet-tabs").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-sheet]");
      if (!btn) return;
      const sname = btn.getAttribute("data-sheet");
      const em = ch.excel_meta;
      $("#excel-sheet-tabs").querySelectorAll("button").forEach((b) => {
        b.className = `btn btn-sm ${b.getAttribute("data-sheet") === sname ? "btn-primary" : "btn-ghost"}`;
      });
      $("#excel-grid-wrap").innerHTML = renderExcelGridTable(
        em.sheets[sname],
        sname === em.active_sheet ? em.target_cells : []
      );
    });
  } else if (ch.tool === "dax") {
    const ed = $("#code-editor");
    const runFn = () => runDaxWorkbench(false);
    const subFn = () => runDaxWorkbench(true);
    bindEditorBehavior(ed, runFn, subFn, saveDraft);
    $("#btn-run-dax").onclick = runFn;
    $("#btn-submit-dax").onclick = subFn;
    $("#btn-reset-code").onclick = () => {
      ed.value = ch.starter_code;
      saveDraft(ed.value);
      runDaxWorkbench(false);
    };
    wireDaxSlicerEvents(() => runDaxWorkbench(false));
  }
}

function wireDaxSlicerEvents(onChange) {
  const container = $("#dax-slicers-container");
  if (!container) return;
  container.addEventListener("change", (e) => {
    if (e.target.id === "dax-groupby") {
      state.daxGroupBy = e.target.value;
      onChange();
    }
  });
  container.addEventListener("click", (e) => {
    if (e.target.id === "dax-clear-slicers") {
      state.daxSlicers = {};
      container.innerHTML = renderDaxSlicersHtml(state.daxGroupBy, state.daxSlicers);
      onChange();
      return;
    }
    const chip = e.target.closest("[data-slicer]");
    if (!chip) return;
    const key = chip.getAttribute("data-slicer");
    const rawVal = chip.getAttribute("data-val");
    const val = key === "year" ? Number(rawVal) : rawVal;
    const arr = state.daxSlicers[key] || [];
    const idx = arr.findIndex((x) => String(x) === String(val));
    if (idx >= 0) arr.splice(idx, 1);
    else arr.push(val);
    if (arr.length) state.daxSlicers[key] = arr;
    else delete state.daxSlicers[key];
    container.innerHTML = renderDaxSlicersHtml(state.daxGroupBy, state.daxSlicers);
    onChange();
  });
}

async function runCodeChallenge(submit) {
  const ch = state.activeChallenge;
  const code = $("#code-editor").value;
  const out = $("#output-area");
  out.innerHTML = `<div class="feedback-banner fb-info">Executing ${ch.tool.toUpperCase()}...</div>`;
  try {
    const res = await api(`/api/run/${ch.tool}`, {
      method: "POST",
      body: JSON.stringify({ challenge_id: ch.id, code, submit }),
    });
    let html = "";
    if (res.mode === "submit") {
      html += `<div class="feedback-banner ${res.passed ? "fb-pass" : "fb-fail"}">${res.passed ? "PASS: " : "NOT YET: "}${esc(res.feedback)}</div>`;
      if (res.summary) {
        state.summary = res.summary;
        updateTopMetrics();
      }
      if (res.progress) {
        ch.progress = res.progress;
        const idxDay = state.curriculum.days.find((d) => d.day === ch.day);
        const sideCh = idxDay?.challenges.find((c) => c.id === ch.id);
        if (sideCh) {
          sideCh.status = res.progress.status;
          sideCh.best_independence = res.progress.best_independence;
        }
        renderSidebar();
      }
      if (res.passed && res.explanation && $("#explanation-slot")) {
        $("#explanation-slot").innerHTML = `<div class="explanation-box"><strong>Key Takeaway:</strong> ${formatTextMd(res.explanation)}</div>`;
      }
    }

    const ex = res.execution;
    if (!ex.ok) {
      html += `<div class="feedback-banner fb-fail">${esc(ex.error)}</div>`;
    } else if (ch.tool === "sql") {
      html += `<div class="muted" style="font-size:12px;margin-bottom:6px">Runtime: ${ex.execution_ms} ms</div>`;
      html += renderDataTable(ex.columns, ex.rows, ex.row_count, ex.truncated);
    } else {
      html += `<div class="muted" style="font-size:12px;margin-bottom:6px">Runtime: ${ex.execution_ms} ms</div>`;
      if (ex.stdout) {
        html += `<pre style="background:var(--bg-input);padding:8px;border-radius:6px;font-size:12px">${esc(ex.stdout)}</pre>`;
      }
      const pv = ex.preview;
      if (pv.kind === "scalar") {
        html += `<div class="feedback-banner fb-info">result = <strong>${esc(pv.scalar)}</strong></div>`;
      } else {
        html += renderDataTable(pv.columns, pv.rows, pv.row_count, pv.truncated);
      }
    }

    if (res.expected_preview && !res.passed) {
      const ep = res.expected_preview;
      html += `<details style="margin-top:10px"><summary style="cursor:pointer;font-size:12.5px;font-weight:700">Expected Output Preview</summary><div style="margin-top:6px">${renderDataTable(ep.columns, ep.rows, ep.row_count, false)}</div></details>`;
    }
    out.innerHTML = html;
  } catch (err) {
    out.innerHTML = `<div class="feedback-banner fb-fail">${esc(err.message)}</div>`;
  }
}

async function runExcelChallenge(submit) {
  const ch = state.activeChallenge;
  const formula = $("#excel-formula").value;
  const out = $("#output-area");
  try {
    const res = await api("/api/run/excel", {
      method: "POST",
      body: JSON.stringify({ challenge_id: ch.id, formula, submit }),
    });
    const em = ch.excel_meta;
    $("#excel-grid-wrap").innerHTML = renderExcelGridTable(res.grid, em.target_cells, res.cell_results || []);
    let bannerCls = "fb-info";
    if (!res.ok) bannerCls = "fb-fail";
    else if (submit) bannerCls = res.passed ? "fb-pass" : "fb-fail";
    out.innerHTML = `<div class="feedback-banner ${bannerCls}">${esc(res.feedback || res.error)}</div>`;

    if (submit && res.summary) {
      state.summary = res.summary;
      updateTopMetrics();
      const idxDay = state.curriculum.days.find((d) => d.day === ch.day);
      const sideCh = idxDay?.challenges.find((c) => c.id === ch.id);
      if (sideCh && res.progress) {
        sideCh.status = res.progress.status;
        sideCh.best_independence = res.progress.best_independence;
      }
      renderSidebar();
      if (res.passed && res.explanation && $("#explanation-slot")) {
        $("#explanation-slot").innerHTML = `<div class="explanation-box"><strong>Key Takeaway:</strong> ${formatTextMd(res.explanation)}</div>`;
      }
    }
  } catch (err) {
    out.innerHTML = `<div class="feedback-banner fb-fail">${esc(err.message)}</div>`;
  }
}

async function runDaxWorkbench(submit) {
  const ch = state.activeChallenge;
  const formula = $("#code-editor").value;
  const out = $("#output-area");
  try {
    const res = await api("/api/run/dax", {
      method: "POST",
      body: JSON.stringify({
        challenge_id: ch.id,
        formula,
        group_by: state.daxGroupBy,
        slicers: state.daxSlicers,
        submit,
      }),
    });
    let html = "";
    if (submit) {
      html += `<div class="feedback-banner ${res.passed ? "fb-pass" : "fb-fail"}">${res.passed ? "PASS: " : "NOT YET: "}${esc(res.feedback)}</div>`;
      if (res.summary) {
        state.summary = res.summary;
        updateTopMetrics();
      }
      if (res.progress) {
        const idxDay = state.curriculum.days.find((d) => d.day === ch.day);
        const sideCh = idxDay?.challenges.find((c) => c.id === ch.id);
        if (sideCh) {
          sideCh.status = res.progress.status;
          sideCh.best_independence = res.progress.best_independence;
        }
        renderSidebar();
      }
      if (res.passed && res.explanation && $("#explanation-slot")) {
        $("#explanation-slot").innerHTML = `<div class="explanation-box"><strong>Key Takeaway:</strong> ${formatTextMd(res.explanation)}</div>`;
      }
    } else if (res.error) {
      html += `<div class="feedback-banner fb-fail">${esc(res.error)}</div>`;
    } else {
      html += `<div class="feedback-banner fb-info">Live Filter-Context Pivot (${esc(state.daxGroupBy)})</div>`;
    }
    html += renderDaxPivotHtml(res.pivot);
    out.innerHTML = html;
  } catch (err) {
    out.innerHTML = `<div class="feedback-banner fb-fail">${esc(err.message)}</div>`;
  }
}

/* Timed Test Flow */
function confirmLeaveActiveExam() {
  if (state.view !== "test_active") return true;
  const ok = window.confirm("You have an active Closed-Book Timed Test running. Leave and discard this attempt?");
  if (ok) stopTestTimer();
  return ok;
}

function stopTestTimer() {
  if (state.testTimerHandle) {
    clearInterval(state.testTimerHandle);
    state.testTimerHandle = null;
  }
}

async function openTestBrief(testId) {
  if (!confirmLeaveActiveExam()) return;
  const t = await api(`/api/test/${encodeURIComponent(testId)}`);
  state.activeTest = t;
  state.view = "test_brief";
  updateExamLockUI();
  renderSidebar();

  const pastRows = (t.attempts || [])
    .map(
      (a) =>
        `<tr><td><strong>${a.score_pct}%</strong> (${a.passed_count}/${a.total_count})</td><td>${Math.floor(a.duration_sec / 60)}m ${a.duration_sec % 60}s</td><td class="muted">${esc(a.completed_at.slice(0, 16).replace("T", " "))}</td></tr>`
    )
    .join("");

  $("#main-content").innerHTML = `
    <div class="brief-wrap">
      <div class="meta-row">
        <span class="tool-badge tool-test">CLOSED-BOOK EXAM</span>
        <span class="chip">${t.duration_mins} minutes</span>
        <span class="chip">${t.questions.length} practical questions</span>
        <span class="chip">Pass >= ${t.pass_pct}%</span>
      </div>
      <h1 style="margin:6px 0 12px 0">${esc(t.title)}</h1>
      <div class="brief-section">
        <p>${esc(t.description)}</p>
        <ul class="brief-list">
          <li><strong>Cheat Sheet &amp; Hints Locked:</strong> Pure recall only. You CAN use Schema Explorer and run code live to inspect outputs before final submission.</li>
          <li><strong>Auto-Submit on Timer End:</strong> When the countdown hits <code>00:00</code>, your current answers submit automatically.</li>
        </ul>
        <button id="btn-start-exam" class="btn btn-primary" type="button" style="margin-top:10px">Start Timed Test Now</button>
      </div>
      ${
        pastRows
          ? `<div class="brief-section">
               <h3>Previous Attempts</h3>
               <table class="data-table"><thead><tr><th>Score</th><th>Duration</th><th>Date</th></tr></thead><tbody>${pastRows}</tbody></table>
             </div>`
          : ""
      }
    </div>
  `;
  $("#btn-start-exam").onclick = startTimedTest;
}

function startTimedTest() {
  const t = state.activeTest;
  state.view = "test_active";
  state.testQuestionIdx = 0;
  state.testAnswers = {};
  for (const q of t.questions) {
    state.testAnswers[q.id] = q.starter_code || "";
  }
  state.testRemainingSec = t.duration_mins * 60;
  state.testStartedAt = Date.now();
  updateExamLockUI();
  renderSidebar();
  renderTestTimerTick();
  stopTestTimer();
  state.testTimerHandle = setInterval(() => {
    state.testRemainingSec -= 1;
    renderTestTimerTick();
    if (state.testRemainingSec <= 0) {
      stopTestTimer();
      submitTimedTest(true);
    }
  }, 1000);
  renderActiveTestQuestion();
}

function renderTestTimerTick() {
  const sec = Math.max(0, state.testRemainingSec);
  const mm = String(Math.floor(sec / 60)).padStart(2, "0");
  const ss = String(sec % 60).padStart(2, "0");
  $("#val-timer").textContent = `${mm}:${ss}`;
}

function renderActiveTestQuestion() {
  const t = state.activeTest;
  const q = t.questions[state.testQuestionIdx];
  if (q.tool === "dax" && q.dax_meta) {
    state.daxGroupBy = q.dax_meta.primary_group_by || "category";
    state.daxSlicers = JSON.parse(JSON.stringify(q.dax_meta.primary_slicers || {}));
  }

  const pills = t.questions
    .map((item, i) => {
      const ans = (state.testAnswers[item.id] || "").trim();
      const changed = ans && ans !== (item.starter_code || "").trim();
      return `<button class="q-pill ${i === state.testQuestionIdx ? "active" : ""} ${changed ? "answered" : ""}" data-qidx="${i}" type="button">Q${i + 1} [${item.tool.toUpperCase()}]</button>`;
    })
    .join("");

  let sandboxHtml = "";
  if (q.tool === "sql" || q.tool === "python") {
    sandboxHtml = `
      <div class="editor-toolbar">
        <button id="test-run-btn" class="btn btn-secondary" type="button">Test / Run Output (Ctrl+Enter)</button>
        <span class="muted" style="font-size:12px">Outputs are live; grading happens when you submit the exam.</span>
      </div>
      <div class="code-wrap">
        <textarea id="test-editor" class="code-editor" spellcheck="false">${esc(state.testAnswers[q.id] || "")}</textarea>
      </div>
      <div id="output-area" class="output-area"><div class="feedback-banner fb-info">Write your solution and test it live.</div></div>
    `;
  } else if (q.tool === "excel") {
    const em = q.excel_meta;
    sandboxHtml = `
      <div class="editor-toolbar">
        <span class="chip">Target: ${esc(em.anchor_cell)} (${esc(em.mode)})</span>
        <button id="test-run-btn" class="btn btn-secondary" type="button">Evaluate Grid</button>
      </div>
      <div class="formula-bar">
        <span class="fx-badge">fx</span>
        <input id="test-editor" class="input formula-input" type="text" value="${esc(state.testAnswers[q.id] || "")}" spellcheck="false" />
      </div>
      <div id="excel-grid-wrap" class="excel-grid-wrap">${renderExcelGridTable(em.sheets[em.active_sheet], em.target_cells)}</div>
      <div id="output-area" class="output-area" style="flex:0 0 auto;max-height:140px;border-top:1px solid var(--border)"></div>
    `;
  } else if (q.tool === "dax") {
    sandboxHtml = `
      <div class="editor-toolbar">
        <button id="test-run-btn" class="btn btn-secondary" type="button">Run on Pivot (Ctrl+Enter)</button>
      </div>
      <div class="code-wrap" style="flex:0 0 155px;min-height:130px">
        <textarea id="test-editor" class="code-editor" spellcheck="false">${esc(state.testAnswers[q.id] || "")}</textarea>
      </div>
      <div id="dax-slicers-container">${renderDaxSlicersHtml(state.daxGroupBy, state.daxSlicers)}</div>
      <div id="output-area" class="output-area"><div id="dax-pivot-box"></div></div>
    `;
  }

  $("#main-content").innerHTML = `
    <div class="test-nav-bar">
      <div class="q-pills">${pills}</div>
      <div class="toolbar-group">
        <button id="test-prev" class="btn btn-sm btn-ghost" ${state.testQuestionIdx === 0 ? "disabled" : ""} type="button">Prev</button>
        <button id="test-next" class="btn btn-sm btn-ghost" ${state.testQuestionIdx === t.questions.length - 1 ? "disabled" : ""} type="button">Next</button>
        <button id="test-submit-all" class="btn btn-success" type="button">Submit Exam</button>
      </div>
    </div>

    <div class="workbench" style="height:calc(100vh - 150px)">
      <section class="pane">
        <div class="pane-scroll">
          <div class="meta-row">
            <span class="tool-badge tool-${esc(q.tool)}">${esc(q.tool.toUpperCase())}</span>
            <span class="chip">Question ${state.testQuestionIdx + 1} of ${t.questions.length}</span>
          </div>
          <h2 style="margin:6px 0 12px 0">${esc(q.title)}</h2>
          <div class="instructions-box">${formatTextMd(q.prompt)}</div>
        </div>
      </section>
      <section class="pane">${sandboxHtml}</section>
    </div>
  `;

  const ed = $("#test-editor");
  const saveCurrent = () => {
    state.testAnswers[q.id] = ed.value;
  };
  bindEditorBehavior(ed, () => runTestQuestionLive(q), null, saveCurrent);
  ed.addEventListener("input", saveCurrent);

  $("#test-run-btn").onclick = () => runTestQuestionLive(q);
  if (q.tool === "dax") {
    wireDaxSlicerEvents(() => runTestQuestionLive(q));
  }

  document.querySelectorAll("[data-qidx]").forEach((b) => {
    b.onclick = () => {
      saveCurrent();
      state.testQuestionIdx = Number(b.getAttribute("data-qidx"));
      renderActiveTestQuestion();
    };
  });
  $("#test-prev").onclick = () => {
    saveCurrent();
    if (state.testQuestionIdx > 0) {
      state.testQuestionIdx -= 1;
      renderActiveTestQuestion();
    }
  };
  $("#test-next").onclick = () => {
    saveCurrent();
    if (state.testQuestionIdx < t.questions.length - 1) {
      state.testQuestionIdx += 1;
      renderActiveTestQuestion();
    }
  };
  $("#test-submit-all").onclick = () => {
    saveCurrent();
    if (window.confirm("Submit your Closed-Book Timed Test for final grading?")) {
      submitTimedTest(false);
    }
  };
}

async function runTestQuestionLive(q) {
  const val = $("#test-editor").value;
  state.testAnswers[q.id] = val;
  const out = $("#output-area");
  try {
    if (q.tool === "sql" || q.tool === "python") {
      const res = await api(`/api/run/${q.tool}`, {
        method: "POST",
        body: JSON.stringify({ code: val, submit: false }),
      });
      const ex = res.execution;
      if (!ex.ok) {
        out.innerHTML = `<div class="feedback-banner fb-fail">${esc(ex.error)}</div>`;
      } else if (q.tool === "sql") {
        out.innerHTML = renderDataTable(ex.columns, ex.rows, ex.row_count, ex.truncated);
      } else {
        const pv = ex.preview;
        out.innerHTML = (ex.stdout ? `<pre>${esc(ex.stdout)}</pre>` : "") + (pv.kind === "scalar" ? `<div class="feedback-banner fb-info">result = ${esc(pv.scalar)}</div>` : renderDataTable(pv.columns, pv.rows, pv.row_count, pv.truncated));
      }
    } else if (q.tool === "excel") {
      const res = await api("/api/run/excel", {
        method: "POST",
        body: JSON.stringify({ challenge_id: q.id, formula: val, submit: false }),
      });
      $("#excel-grid-wrap").innerHTML = renderExcelGridTable(res.grid, q.excel_meta.target_cells, res.cell_results || []);
      out.innerHTML = `<div class="feedback-banner ${res.ok ? "fb-info" : "fb-fail"}">${esc(res.feedback || res.error)}</div>`;
    } else if (q.tool === "dax") {
      const res = await api("/api/run/dax", {
        method: "POST",
        body: JSON.stringify({ challenge_id: q.id, formula: val, group_by: state.daxGroupBy, slicers: state.daxSlicers, submit: false }),
      });
      out.innerHTML = (res.error ? `<div class="feedback-banner fb-fail">${esc(res.error)}</div>` : "") + renderDaxPivotHtml(res.pivot);
    }
  } catch (err) {
    out.innerHTML = `<div class="feedback-banner fb-fail">${esc(err.message)}</div>`;
  }
}

async function submitTimedTest(autoSubmitted) {
  stopTestTimer();
  const t = state.activeTest;
  const elapsed = Math.max(1, Math.round((Date.now() - state.testStartedAt) / 1000));
  const payload = {
    duration_sec: elapsed,
    answers: t.questions.map((q) => ({ question_id: q.id, answer: state.testAnswers[q.id] || "" })),
  };
  const res = await api(`/api/test/${encodeURIComponent(t.id)}/submit`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
  state.view = "test_results";
  state.summary = res.summary;
  updateTopMetrics();
  updateExamLockUI();
  await refreshCurriculum();
  renderSidebar();

  const cards = res.details
    .map(
      (d, idx) => `
      <div class="brief-section" style="border-left:4px solid ${d.passed ? "var(--green)" : "var(--red)"}">
        <div class="meta-row">
          <span class="tool-badge tool-${esc(d.tool)}">${esc(d.tool.toUpperCase())}</span>
          <strong>Q${idx + 1}: ${esc(d.title)}</strong>
          <span class="chip" style="color:${d.passed ? "var(--green)" : "var(--red)"}">${d.passed ? "PASS" : "FAIL"}</span>
        </div>
        <p style="margin:6px 0">${esc(d.feedback)}</p>
        <details>
          <summary style="cursor:pointer;font-size:12.5px;font-weight:700">Compare Your Answer vs Reference Solution</summary>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:8px">
            <div><small class="muted">Your Submission</small><pre style="background:var(--bg-input);padding:8px;border-radius:6px;overflow:auto;font-size:12px">${esc(d.user_answer || "(blank)")}</pre></div>
            <div><small class="muted">Reference Solution</small><pre style="background:var(--bg-input);padding:8px;border-radius:6px;overflow:auto;font-size:12px">${esc(d.reference_solution)}</pre></div>
          </div>
        </details>
      </div>
    `
    )
    .join("");

  $("#main-content").innerHTML = `
    <div class="brief-wrap">
      <div class="hero-card">
        <div>
          <h1>${esc(t.title)} — Results ${autoSubmitted ? "(Time Expired)" : ""}</h1>
          <p>Score: <strong>${res.score_pct}%</strong> (${res.passed_count} / ${res.total_count} passed) • Pass threshold: ${res.pass_pct}% • Time: ${Math.floor(res.duration_sec / 60)}m ${res.duration_sec % 60}s</p>
        </div>
        <div class="toolbar-group">
          <span class="chip" style="font-size:14px;padding:6px 14px;border-color:${res.passed_exam ? "var(--green)" : "var(--red)"};color:${res.passed_exam ? "var(--green)" : "var(--red)"}">${res.passed_exam ? "EXAM PASSED" : "NEEDS REVIEW"}</span>
          <button class="btn btn-primary" data-action="go-dashboard" type="button">Back to Dashboard</button>
        </div>
      </div>
      ${cards}
    </div>
  `;
}

/* Modals: Schema, Cheat Sheet, Downloads */
async function openSchemaModal() {
  const dlg = $("#dialog-schema");
  dlg.showModal();
  if (!state.schemaCache) {
    state.schemaCache = await api("/api/schema");
  }
  const s = state.schemaCache;
  const rels = s.relationships
    .map((r) => `<li><code>${esc(r.from)}</code> <strong>(${esc(r.cardinality)})</strong> &rarr; <code>${esc(r.to)}</code></li>`)
    .join("");
  const tables = s.tables
    .map(
      (t) => `
      <details class="cs-card" ${t.name === "fact_orders" ? "open" : ""}>
        <summary style="cursor:pointer;font-weight:700"><code>${esc(t.name)}</code> <span class="muted">(${t.row_count} rows, ${t.columns.length} cols)</span></summary>
        <p class="muted" style="font-size:12px;margin:8px 0">${t.columns.map((c) => `<code>${esc(c.name)}</code> <small>(${esc(c.type)})</small>`).join(" • ")}</p>
        ${renderDataTable(t.sample_columns, t.sample_rows)}
      </details>
    `
    )
    .join("");
  $("#schema-modal-body").innerHTML = `
    <div class="cs-card">
      <h3 style="margin-top:0">Star-Schema Relationships</h3>
      <ul class="brief-list">${rels}</ul>
    </div>
    ${tables}
  `;
}

async function openCheatsheetModal() {
  if (state.view === "test_active") return;
  const dlg = $("#dialog-cheatsheet");
  dlg.showModal();
  if (!state.cheatsheetCache) {
    state.cheatsheetCache = await api("/api/cheatsheet");
  }
  renderCheatsheetBody();
}

function renderCheatsheetBody() {
  const data = state.cheatsheetCache;
  if (!data) return;
  const q = ($("#cs-search").value || "").trim().toLowerCase();

  $("#cs-tabs").innerHTML = data.tools
    .map(
      (t) =>
        `<button class="btn btn-sm ${t.id === state.csActiveTool ? "btn-primary" : "btn-ghost"}" data-cs-tool="${t.id}" type="button">${esc(t.id.toUpperCase())}</button>`
    )
    .join("");

  const active = data.tools.find((t) => t.id === state.csActiveTool) || data.tools[0];
  const secs = active.sections.filter((sec) => {
    if (!q) return true;
    return (
      sec.title.toLowerCase().includes(q) ||
      sec.content.toLowerCase().includes(q) ||
      sec.code.toLowerCase().includes(q) ||
      sec.tags.some((tg) => tg.includes(q))
    );
  });

  $("#cs-content").innerHTML = `
    <p class="muted">${esc(active.summary)}</p>
    ${
      secs.length
        ? secs
            .map(
              (s) => `
          <div class="cs-card">
            <h4 style="margin:0 0 6px 0">${esc(s.title)}</h4>
            <p style="margin:0 0 8px 0;font-size:13px">${esc(s.content)}</p>
            <pre><code>${esc(s.code)}</code></pre>
            ${s.tsql_note ? `<div class="muted" style="font-size:12px"><strong>T-SQL Note:</strong> ${esc(s.tsql_note)}</div>` : ""}
          </div>
        `
            )
            .join("")
        : `<p class="muted">No matching cheat sheet entries.</p>`
    }
  `;
}

async function refreshCurriculum() {
  const data = await api("/api/curriculum");
  state.curriculum = { days: data.days };
  state.summary = data.summary;
  state.settings = data.settings;
  applyTheme(state.settings.theme);
  applyNoPasteUI();
  updateTopMetrics();
}

/* Global Event Delegation */
function setupGlobalListeners() {
  $("#btn-home").onclick = () => {
    if (confirmLeaveActiveExam()) renderDashboard();
  };
  $("#nav-dashboard").onclick = () => {
    if (confirmLeaveActiveExam()) renderDashboard();
  };
  $("#btn-schema").onclick = openSchemaModal;
  $("#btn-cheatsheet").onclick = openCheatsheetModal;
  $("#btn-downloads").onclick = () => $("#dialog-downloads").showModal();

  $("#btn-theme").onclick = async () => {
    const next = state.settings.theme === "dark" ? "light" : "dark";
    applyTheme(next);
    await api("/api/settings", { method: "POST", body: JSON.stringify({ theme: next }) });
  };

  $("#btn-nopaste").onclick = async () => {
    const next = !state.settings.strict_no_paste;
    state.settings.strict_no_paste = next;
    applyNoPasteUI();
    await api("/api/settings", { method: "POST", body: JSON.stringify({ strict_no_paste: next }) });
  };

  document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.onclick = () => document.getElementById(btn.getAttribute("data-close")).close();
  });
  document.querySelectorAll("dialog.modal").forEach((dlg) => {
    dlg.addEventListener("click", (e) => {
      if (e.target === dlg) dlg.close();
    });
  });

  $("#cs-tabs").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-cs-tool]");
    if (!btn) return;
    state.csActiveTool = btn.getAttribute("data-cs-tool");
    renderCheatsheetBody();
  });
  $("#cs-search").addEventListener("input", renderCheatsheetBody);

  $("#btn-verify-xlsx").onclick = async () => {
    const inp = $("#xlsx-upload");
    const box = $("#xlsx-verify-results");
    if (!inp.files || !inp.files.length) {
      box.innerHTML = `<div class="feedback-banner fb-fail" style="margin-top:8px">Choose a saved .xlsx file first.</div>`;
      return;
    }
    const fd = new FormData();
    fd.append("file", inp.files[0]);
    const res = await fetch("/api/exports/verify-excel", { method: "POST", body: fd }).then((r) => r.json());
    if (!res.ok) {
      box.innerHTML = `<div class="feedback-banner fb-fail" style="margin-top:8px">${esc(res.error)}</div>`;
      return;
    }
    box.innerHTML = `
      <div style="margin-top:8px">
        ${res.tasks
          .map(
            (t) =>
              `<div class="feedback-banner ${t.passed ? "fb-pass" : "fb-fail"}" style="margin-bottom:6px">${esc(t.task_id)}: ${t.passed ? "PASS" : `Expected ${esc(t.expected)}, got ${esc(t.actual)}`}</div>`
          )
          .join("")}
      </div>
    `;
  };

  $("#btn-reset-all").onclick = async () => {
    if (!window.confirm("Reset ALL challenge progress, independence metrics, and test scores?")) return;
    await api("/api/progress/reset", { method: "POST", body: JSON.stringify({}) });
    await refreshCurriculum();
    $("#dialog-downloads").close();
    renderDashboard();
  };

  document.body.addEventListener("click", async (e) => {
    const el = e.target.closest("[data-action]");
    if (!el) return;
    const action = el.getAttribute("data-action");
    if (action === "toggle-day") {
      const d = Number(el.getAttribute("data-day"));
      if (state.openDays.has(d)) state.openDays.delete(d);
      else state.openDays.add(d);
      renderSidebar();
    } else if (action === "open-brief") {
      renderDayBrief(Number(el.getAttribute("data-day")));
    } else if (action === "open-challenge") {
      await openChallenge(el.getAttribute("data-id"));
    } else if (action === "open-test") {
      await openTestBrief(el.getAttribute("data-test-id"));
    } else if (action === "go-dashboard") {
      renderDashboard();
    } else if (action === "unlock-hint") {
      const tier = Number(el.getAttribute("data-tier"));
      if (tier === 3 && !window.confirm("Viewing Hint 3 (Full Solution) will mark this challenge's Independence badge as 'Solution Viewed'. Continue?")) {
        return;
      }
      const ch = state.activeChallenge;
      const res = await api(`/api/challenge/${encodeURIComponent(ch.id)}/hint`, {
        method: "POST",
        body: JSON.stringify({ tier }),
      });
      ch.hints[tier - 1] = { tier, unlocked: true, text: res.text };
      ch.progress = res.progress;
      state.summary = res.summary;
      updateTopMetrics();
      $("#hints-container").innerHTML = renderHintsHtml(ch);
    }
  });
}

async function init() {
  setupGlobalListeners();
  await refreshCurriculum();
  renderDashboard();
}

init();
