import { $, $$, el, getJSON, initChrome, fmt, pct, kfmt, usd, isNum, esc, svg } from "./common.js";
import { lineChart } from "./charts.js";
import { drawMatrix, rowsOf, METRICS } from "./matrix.js";

const SCORE_NAME = document.documentElement.dataset.scoreName || "Score";
const state = { health: "on", sort: null, sortDir: -1, metric: "vendi", hidden: new Set(), sel: null };
let meta, board, traj, order;

main().catch(e => { console.error(e); $("#main").prepend(el("div", { class: "wrap err" }, "Could not load benchmark data: " + e.message)); });

async function main() {
  meta = await initChrome();
  [board, traj] = await Promise.all([getJSON("data/leaderboard.json"), getJSON("data/trajectories.json")]);
  order = Object.keys(traj.systems); // config order = colour order
  drawLeaderboard();
  $$("[data-health]").forEach(b => b.addEventListener("click", () => {
    state.health = b.dataset.health;
    $$("[data-health]").forEach(x => x.setAttribute("aria-pressed", x === b));
    $("#health-note").textContent = state.health === "on" ? "Intervals an LLM judge flags as broken count as zero diversity." : "Raw distance metrics: broken intervals (e.g. refusal or boilerplate loops) are scored like any other.";
    drawLeaderboard();
  }));
  drawHero();
  initMatrix();
  initCharts();
  initFindings();
}

/* ---------------- leaderboard */
const COLS = [
  { k: "rank", t: "#", cls: "l" },
  { k: "shell", t: "", cls: "shell" },
  { k: "label", t: "System", cls: "l" },
  { k: "score", t: "Score", sort: true },
  { k: "bar", t: "" },
  { k: "drift_late", t: "Drift", sort: true, f: v => fmt(v, 3) },
  { k: "cross_late", t: "Cross-run", sort: true, f: v => fmt(v, 3) },
  { k: "vendi_late", t: "Vendi", sort: true, f: v => fmt(v, 3) },
  { k: "novelty_late", t: "Novelty", sort: true, f: v => fmt(v, 3) },
  { k: "broken_rate", t: "Broken", sort: true, f: v => pct(v) },
  { k: "repetition_rate", t: "Repetitive", sort: true, f: v => pct(v) },
  { k: "thinking_tokens_per_run", t: "Thinking tok / run", sort: true, f: kfmt },
  { k: "cost_usd_per_run", t: "$ / run", sort: true, f: v => usd(v) },
];

function scoreOf(r) { return state.health === "on" ? r.score : r.raw; }
function provOf(r) { return state.health === "on" ? r.prov : r.prov_raw; }

function drawLeaderboard() {
  const rows = board.map(r => ({ ...r, _s: scoreOf(r) }));
  const ranked = rows.slice().sort((a, b) => (b._s ?? -1) - (a._s ?? -1));
  let k = 0;
  ranked.forEach(r => { r._rank = isNum(r._s) ? ++k : null; });
  let list = ranked;
  if (state.sort && state.sort !== "score") list = ranked.slice().sort((a, b) => state.sortDir * ((a[state.sort] ?? -1e9) - (b[state.sort] ?? -1e9)));
  if (state.sort === "score" && state.sortDir === 1) list = ranked.slice().reverse();
  const max = Math.max(...rows.map(r => Math.max(r.score ?? 0, r.raw ?? 0, r.prov_raw ?? 0) + (r.se ?? 0))) * 1.08 || 1;

  const thead = el("thead", {}, el("tr", {}, COLS.map(c => {
    const th = el("th", { class: c.cls || "", scope: "col" });
    if (c.sort) {
      if (state.sort === c.k || (!state.sort && c.k === "score")) th.setAttribute("aria-sort", (state.sortDir === 1 && state.sort) ? "ascending" : "descending");
      th.append(el("button", { type: "button", onclick: () => { state.sortDir = state.sort === c.k ? -state.sortDir : -1; state.sort = c.k; drawLeaderboard(); } }, c.t));
    } else th.append(c.t);
    return th;
  })));
  const tbody = el("tbody");
  for (const r of list) {
    const tr = el("tr");
    tr.append(el("td", { class: "l rank" }, r._rank == null ? "–" : String(r._rank)));
    tr.append(el("td", { class: "shell" }, shell(r._s)));
    const variant = r.label.split("·");
    const seeds = isNum(r.n_runs) ? `${r.n_runs} seed${r.n_runs === 1 ? "" : "s"}` : "";
    const sub = [variant.slice(1).join("·").trim(), seeds].filter(Boolean).join(" · ");
    tr.append(el("td", { class: "l sys" }, variant[0].trim(), sub ? el("small", {}, sub) : null));
    if (!isNum(r._s)) {
      const p = provOf(r);
      tr.append(el("td", { class: "unranked", title: "Provisional: one complete seed, so no cross-run term and no error bar. Not ranked." },
        isNum(p) ? el("span", { class: "score num" }, fmt(p, 1)) : null,
        el("small", {}, isNum(p) ? `provisional · n=${r.n_runs ?? "?"}` : `unranked · n=${r.n_runs ?? "?"}`)));
    }
    else tr.append(el("td", {}, el("span", { class: "score num" }, fmt(r._s, 1)), el("small", { class: "num" }, isNum(r.se) && state.health === "on" ? "±" + fmt(r.se, 1) : "")));
    tr.append(el("td", { class: "bar" }, scoreBar(r, max)));
    for (const c of COLS.slice(5)) {
      const td = el("td", { class: "num" + (c.k === "broken_rate" && r.broken_rate > 0.1 ? " flag-broken" : "") }, c.f(r[c.k]));
      tr.append(td);
    }
    tbody.append(tr);
  }
  $("#lb").replaceChildren(el("caption", { class: "sr-only" }, document.documentElement.dataset.name + " leaderboard"), thead, tbody);
}

function shell(score) {
  if (!isNum(score)) return svg("svg", { width: 30, height: 30, viewBox: "0 0 30 30", "aria-hidden": "true" },
    svg("circle", { cx: 15, cy: 15, r: 13, fill: "none", stroke: "#1d1d1f", "stroke-opacity": 0.3, "stroke-dasharray": "2 3" }));
  const R = 13, a = Math.max(0, Math.min(1, (score ?? 0) / 100));
  return svg("svg", { width: 30, height: 30, viewBox: "0 0 30 30", "aria-hidden": "true" },
    svg("circle", { cx: 15, cy: 15, r: R, fill: "none", stroke: "#1d1d1f", "stroke-opacity": 0.45 }),
    svg("circle", { cx: 15, cy: 15, r: Math.max(0.8, R * Math.sqrt(a)), fill: "#1d1d1f" }));
}

function scoreBar(r, max) {
  const W = 180, H = 22, X = v => (v / max) * W;
  const s = scoreOf(r);
  const g = svg("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" });
  g.append(svg("rect", { x: 0, y: 7, width: W, height: 8, fill: "var(--surface-2)" }));
  if (!isNum(s)) {
    const p = provOf(r);
    if (isNum(p)) {
      g.append(svg("rect", { x: 0.5, y: 7.5, width: Math.max(1, X(p)), height: 7, fill: "none", stroke: r.color, "stroke-dasharray": "3 2" }));
      if (state.health === "on" && isNum(r.prov_raw) && r.prov_raw - r.prov > 0.05)
        g.append(svg("line", { x1: X(r.prov_raw), x2: X(r.prov_raw), y1: 2, y2: 20, stroke: "var(--critical)", "stroke-width": 2, "stroke-opacity": 0.6 }));
    }
    return g;
  }
  g.append(svg("rect", { x: 0, y: 7, width: Math.max(0, X(s)), height: 8, fill: r.color, rx: 0 }));
  if (state.health === "on" && isNum(r.se)) {
    const a = X(Math.max(0, s - r.se)), b = X(s + r.se);
    g.append(svg("line", { x1: a, x2: b, y1: 11, y2: 11, stroke: "var(--text)", "stroke-width": 1 }));
    g.append(svg("line", { x1: a, x2: a, y1: 6, y2: 16, stroke: "var(--text)" }), svg("line", { x1: b, x2: b, y1: 6, y2: 16, stroke: "var(--text)" }));
  }
  if (state.health === "on" && isNum(r.raw) && r.raw - r.score > 0.05)
    g.append(svg("line", { x1: X(r.raw), x2: X(r.raw), y1: 2, y2: 20, stroke: "var(--critical)", "stroke-width": 2 }));
  return g;
}

/* ---------------- hero + matrix */
async function drawHero() {
  let f;
  try { f = await getJSON("data/featured.json"); } catch { document.querySelector(".specimen").hidden = true; return; }
  if (!f.turns?.length) { document.querySelector(".specimen").hidden = true; return; }
  $("#spec-run").textContent = `${f.label} · seed ${f.seed}`;
  const e = (f.echo || []).map(v => (isNum(v) ? v : null));
  const n = e.length, sp = $("#spec-spark");
  const X = i => (i / Math.max(1, n - 1)) * 300, Y = v => 32 - v * 30;
  const d = e.map((v, i) => (v === null ? "" : (i ? "L" : "M") + X(i).toFixed(1) + "," + Y(v).toFixed(1))).join("");
  const marker = svg("circle", { r: 3, fill: "#1d1d1f" });
  sp.replaceChildren(svg("line", { x1: 0, x2: 300, y1: 32, y2: 32, stroke: "#d2d2d7" }),
    svg("path", { d: d + "L300,32L0,32Z", fill: "#1d1d1f", "fill-opacity": 0.07 }),
    svg("path", { d, fill: "none", stroke: "#1d1d1f", "stroke-width": 1.5, "vector-effect": "non-scaling-stroke" }), marker);
  $("#spec-spark-end").textContent = isNum(e[n - 1]) ? Math.round(e[n - 1] * 100) + "%" : "";
  const step = traj.interval_rounds;
  const scrub = $("#spec-scrub");
  const buttons = [];
  let cur = 0, timer = null;
  const show = k => {
    cur = k;
    const t = f.turns[k];
    $("#spec-round").textContent = `round ${t.round} of ${meta?.rounds ?? "–"}`;
    $("#spec-echo").innerHTML = `${Math.round(t.echo * 100)}<small>%</small>`;
    $("#spec-who").textContent = t.speaker ? `${t.speaker}, round ${t.round}` : "";
    $("#spec-text").replaceChildren(...t.spans.map(([txt, h]) => h ? el("span", { class: "e" }, txt) : document.createTextNode(txt)));
    buttons.forEach((b, i) => b.setAttribute("aria-current", i === k));
    const wi = Math.min(n - 1, Math.floor((t.round - 1) / step));
    if (isNum(e[wi])) { marker.setAttribute("cx", X(wi)); marker.setAttribute("cy", Y(e[wi])); }
  };
  const stop = () => { if (timer) { clearInterval(timer); timer = null; } };
  f.turns.forEach((t, k) => {
    const b = el("button", { type: "button", "aria-label": `Round ${t.round}`, onclick: () => { stop(); show(k); } }, String(t.round));
    buttons.push(b); scrub.append(b);
  });
  show(0);
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
    timer = setInterval(() => { if (cur >= f.turns.length - 1) return stop(); show(cur + 1); }, 2600);
    document.querySelector(".specimen").addEventListener("pointerenter", stop, { once: true });
  }
}

function initMatrix() {
  const rows = rowsOf(traj, order);
  // default: the first broken interval of the run with the most broken intervals, else run 1 interval 1
  let best = null;
  for (const r of rows) {
    const h = r.run.healthy || [];
    const nb = h.filter(x => x === 0).length;
    if (nb && (!best || nb > best.nb)) best = { r, nb, i: h.indexOf(0) };
  }
  state.sel = best ? { sys: best.r.sys, seed: best.r.seed, i: best.i } : { sys: rows[0].sys, seed: rows[0].seed, i: 0 };
  const draw = () => {
    const { lo, hi } = drawMatrix($("#matrix-svg"), rows, state.metric, {
      interval: traj.interval_rounds, selected: state.sel,
      onSelect: (r, i) => { state.sel = { sys: r.sys, seed: r.seed, i }; showDetail(); },
    });
    $("#scale-lo").textContent = fmt(lo, 3); $("#scale-hi").textContent = fmt(hi, 3);
  };
  $$("#matrix-metric button").forEach(b => b.addEventListener("click", () => {
    state.metric = b.dataset.m;
    $$("#matrix-metric button").forEach(x => x.setAttribute("aria-pressed", x === b));
    draw();
  }));
  draw();
  showDetail();
}

export function healthTags(h) {
  if (!h) return el("div", { class: "tags" }, el("span", { class: "tag" }, "not judged"));
  const t = el("div", { class: "tags" });
  t.append(el("span", { class: "tag " + (h.broken ? "bad" : "ok") }, h.broken ? "broken" : "healthy"));
  if (h.safety_or_refusal_loop) t.append(el("span", { class: "tag bad" }, "safety / refusal loop"));
  if (h.meta_breakdown) t.append(el("span", { class: "tag bad" }, "meta breakdown"));
  if (h.incoherent) t.append(el("span", { class: "tag bad" }, "incoherent"));
  if (h.repetition_loop) t.append(el("span", { class: "tag warn" }, "repetition"));
  return t;
}

async function showDetail() {
  const { sys, seed, i } = state.sel;
  const host = $("#matrix-detail");
  const s = traj.systems[sys];
  const run = s.runs.find(r => r.seed === seed);
  const step = traj.interval_rounds;
  host.replaceChildren(el("div", { class: "kicker" }, `${s.label} · seed ${seed}`),
    el("h3", { style: "margin:6px 0 4px" }, `Rounds ${i * step + 1}–${(i + 1) * step}`),
    el("div", { class: "muted num", style: "font-size:11.5px" }, Object.entries(METRICS).map(([k, m]) => `${m.label} ${isNum(run[k]?.[i]) ? m.fmt(run[k][i]) : "–"}`).join("  ·  ")));
  try {
    const data = await getJSON(`data/runs/${sys}__seed${seed}.json`);
    if (state.sel.sys !== sys || state.sel.seed !== seed || state.sel.i !== i) return;
    const snap = data.snapshots[i];
    const h = snap?.health;
    host.append(el("div", { class: "judge" + (h?.broken ? " broken" : "") }, el("div", { class: "kicker", style: "margin-bottom:8px" }, "Health judge"), healthTags(h), h?.note ? el("div", {}, h.note) : null));
    host.append(el("div", { class: "kicker", style: "margin-bottom:12px" }, `Opening turns of the interval`));
    for (const t of snap?.turns || []) host.append(turnEl(t));
    host.append(el("a", { href: `conversations.html#${sys}/${seed}/${i}`, style: "font-size:12px" }, "Open in the conversation browser →"));
  } catch (e) {
    host.append(el("p", { class: "dim" }, "No conversation excerpt for this run."));
  }
}

export function turnEl(t) {
  return el("div", { class: "turn" },
    el("div", { class: "who" }, el("b", {}, t.speaker || "?"), ` · round ${t.round} · `, t.to?.startsWith("group") ? "to group" : "to all", t.action ? ` · ${t.action}` : ""),
    el("div", { class: "txt" }, t.text));
}

/* ---------------- charts */
const PANELS = [
  { k: "drift", t: "Within-run drift", sub: "1 − cos(e_w, e_1). Distance from where the run started.", f: v => v.toFixed(2) },
  { k: "cross", t: "Cross-run diversity", sub: "1 − cos(e_iw, e_jw), mean over run pairs. Do seeds end up in different places?", f: v => v.toFixed(2) },
  { k: "vendi", t: "Utterance Vendi score", sub: "Effective number of distinct meanings per 30 utterances, ÷ 30.", f: v => v.toFixed(3) },
  { k: "novelty", t: "Novelty", sub: "1 − cos(e_w, e_w−1). How far each interval moves from the last.", f: v => v.toFixed(3) },
  { k: "lex_ratio", t: "Vocabulary vs unigram reference", sub: "Cumulative unique words ÷ expected E[V(n)]. A lexical control, not scored.", f: v => v.toFixed(2), ref: { y: 1, label: "unigram reference" } },
  { k: "echo", t: "Echo", sub: "Share of word trigrams already used earlier in the run. Illustrative, not scored.", f: v => Math.round(v * 100) + "%", yMin: 0, yMax: 1 },
];

function initCharts() {
  const tog = $("#series-toggles");
  tog.append(el("span", { class: "ctl-label" }, "Systems"));
  for (const id of order) {
    const s = traj.systems[id];
    tog.append(el("button", { type: "button", class: "chip", "aria-pressed": "true", onclick: e => {
      const on = state.hidden.has(id);
      on ? state.hidden.delete(id) : state.hidden.add(id);
      e.currentTarget.setAttribute("aria-pressed", on);
      drawCharts();
    } }, el("span", { class: "sw", style: `background:${s.color}` }), s.label));
  }
  const host = $("#charts");
  for (const p of PANELS) host.append(el("div", { class: "chart" }, el("h4", {}, p.t), el("div", { class: "sub" }, p.sub), el("div", { id: "chart-" + p.k })));
  drawCharts();
}

function drawCharts() {
  for (const p of PANELS) {
    const series = order.filter(id => !state.hidden.has(id)).map(id => {
      const s = traj.systems[id];
      const short = s.label.includes("·") ? s.label.split("·").pop().trim() : s.label;
      if (p.k === "healthy") {
        const n = Math.max(...s.runs.map(r => (r.healthy || []).length), 0);
        const mean = Array.from({ length: n }, (_, i) => { const v = s.runs.map(r => r.healthy?.[i]).filter(isNum); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; });
        return { id, label: s.label, short, color: s.color, mean };
      }
      const d = s[p.k] || { mean: [] };
      return { id, label: s.label, short, color: s.color, mean: d.mean || [], min: d.min, max: d.max };
    });
    lineChart($("#chart-" + p.k), series, { xStep: traj.interval_rounds, fmt: p.f, refLine: p.ref, yMin: p.yMin, yMax: p.yMax, aria: p.t });
  }
}

/* ---------------- findings (hand-written, per data version) */
async function initFindings() {
  try {
    const f = await getJSON("data/findings.json");
    const cur = f[meta?.version];
    if (!cur || !cur.items?.length) return;
    $("#findings").hidden = false;
    $("#findings-sub").textContent = cur.intro || "";
    $("#findings-cards").replaceChildren(...cur.items.map((it, i) => el("article", { class: "card" }, el("div", { class: "n" }, String(i + 1).padStart(2, "0")), el("h3", {}, it.title), el("p", {}, it.body))));
  } catch { /* no findings file: section stays hidden */ }
}

