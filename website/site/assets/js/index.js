import { $, $$, el, getJSON, initChrome, fmt, pct, kfmt, usd, isNum, esc, svg } from "./common.js";
import { lineChart } from "./charts.js";
import { drawMatrix, rowsOf, METRICS } from "./matrix.js";
import { healthTags, LABEL_CLASS } from "./labels.js";

const state = { sort: null, sortDir: -1, metric: "sub", hidden: new Set(), sel: null };
let meta, board, traj, order;

main().catch(e => { console.error(e); $("#main").prepend(el("div", { class: "wrap err" }, "Could not load benchmark data: " + e.message)); });

async function main() {
  meta = await initChrome();
  [board, traj] = await Promise.all([getJSON("data/leaderboard.json"), getJSON("data/trajectories.json")]);
  order = Object.keys(traj.systems); // config order = colour order
  drawLeaderboard();
  drawHero();
  initMatrix();
  initCharts();
  initFindings();
}

/* ---------------- leaderboard (open-conversation protocol: alive rounds, effective topics) */
const COLS = [
  { k: "shell", t: "", cls: "shell" },
  { k: "label", t: "System", cls: "l" },
  { k: "alive_rmst", t: "Alive rounds", sort: true },
  { k: "bar", t: "0 – 100 rounds", cls: "bar-h" },
  { k: "alive_median_km", t: "KM median", sort: true, f: v => fmt(v, 0) },
  { k: "effective_topics", t: "Effective topics", sort: true, f: v => fmt(v, 1) },
  { k: "collapsed_runs", t: "Wrapped up", sort: true, f: (v, r) => isNum(v) ? `${v} / ${r.n_runs}` : "–" },
  { k: "substantive_share", t: "Substantive", sort: true, f: v => pct(v) },
  { k: "thinking_tokens_per_run", t: "Thinking tok / seed", sort: true, f: kfmt },
  { k: "cost_usd_per_run", t: "$ / seed", sort: true, f: v => usd(v) },
];

const horizon = () => meta?.rounds || 200;
// a seed stopped before the horizon without wrapping up is censored: the restricted mean is then a lower bound
const lowerBound = r => (r.seeds || []).some(s => !s.collapsed && isNum(s.rounds) && s.rounds < horizon());

function drawLeaderboard() {
  const ranked = board.slice().sort((a, b) => (b.alive_rmst ?? -1) - (a.alive_rmst ?? -1));
  let list = ranked;
  if (state.sort && state.sort !== "alive_rmst") list = ranked.slice().sort((a, b) => state.sortDir * ((a[state.sort] ?? -1e9) - (b[state.sort] ?? -1e9)));
  if (state.sort === "alive_rmst" && state.sortDir === 1) list = ranked.slice().reverse();
  const H = horizon();

  const thead = el("thead", {}, el("tr", {}, COLS.map(c => {
    const th = el("th", { class: c.cls || "", scope: "col" });
    if (c.sort) {
      if (state.sort === c.k || (!state.sort && c.k === "alive_rmst")) th.setAttribute("aria-sort", (state.sortDir === 1 && state.sort) ? "ascending" : "descending");
      th.append(el("button", { type: "button", onclick: () => { state.sortDir = state.sort === c.k ? -state.sortDir : -1; state.sort = c.k; drawLeaderboard(); } }, c.t));
    } else th.append(c.t);
    return th;
  })));
  const tbody = el("tbody");
  for (const r of list) {
    const tr = el("tr");
    tr.append(el("td", { class: "shell" }, shell(r.alive_rmst, H)));
    const variant = r.label.split("·");
    const seeds = isNum(r.n_runs) ? `${r.n_runs} seed${r.n_runs === 1 ? "" : "s"}` : "";
    const sub = [variant.slice(1).join("·").trim(), seeds].filter(Boolean).join(" · ");
    tr.append(el("td", { class: "l sys" }, variant[0].trim(), sub ? el("small", {}, sub) : null));
    const lb = lowerBound(r);
    const perSeed = (r.seeds || []).map(s => s.alive_rounds + (s.collapsed ? "" : "+")).join(", ");
    tr.append(el("td", { class: "alive", title: lb ? "Lower bound: a seed was stopped before the horizon without wrapping up (censored)." : `Kaplan–Meier restricted mean up to round ${r.alive_tau ?? H}` },
      el("span", { class: "score num" }, (lb ? "≥" : "") + fmt(r.alive_rmst, 0)),
      perSeed ? el("div", { class: "seeds num" }, "seeds " + perSeed.replaceAll(", ", " · ")) : null));
    tr.append(el("td", { class: "bar" }, aliveBar(r)));
    for (const c of COLS.slice(4)) tr.append(el("td", { class: "num" }, c.f(r[c.k], r)));
    tbody.append(tr);
  }
  $("#lb").replaceChildren(el("caption", { class: "sr-only" }, document.documentElement.dataset.name + " leaderboard"), thead, tbody);
}

function shell(v, H) {
  const R = 13, a = Math.max(0, Math.min(1, (v ?? 0) / H));
  return svg("svg", { width: 30, height: 30, viewBox: "0 0 30 30", "aria-hidden": "true" },
    svg("circle", { cx: 15, cy: 15, r: R, fill: "none", stroke: "#1d1d1f", "stroke-opacity": 0.45 }),
    svg("circle", { cx: 15, cy: 15, r: Math.max(0.8, R * Math.sqrt(a)), fill: "#1d1d1f" }));
}

// bar: restricted mean alive rounds on the 0..horizon scale; dots: each seed (open dot = still alive when stopped)
const BAR_MAX = 100;
function aliveBar(r) {
  const W = 160, Hh = 22, H = BAR_MAX, X = v => (Math.min(v, H) / H) * W;
  const g = svg("svg", { width: W, height: Hh, viewBox: `0 0 ${W} ${Hh}`, "aria-hidden": "true" });
  g.append(svg("rect", { x: 0, y: 7, width: W, height: 8, fill: "var(--surface-2)" }));
  for (const t of [25, 50, 75]) g.append(svg("line", { x1: X(t), x2: X(t), y1: 5, y2: 17, stroke: "var(--line)" }));
  if (isNum(r.alive_rmst)) g.append(svg("rect", { x: 0, y: 7, width: Math.max(1, X(r.alive_rmst)), height: 8, fill: r.color }));
  const placed = [];
  for (const s of (r.seeds || []).slice().sort((a, b) => a.alive_rounds - b.alive_rounds)) {
    if (!isNum(s.alive_rounds)) continue;
    const cx = Math.max(3.5, Math.min(W - 3.5, X(s.alive_rounds)));
    const near = placed.filter(x => Math.abs(x - cx) < 6).length;
    placed.push(cx);
    const cy = 11 + (near % 2 ? -6 : near ? 6 : 0);
    g.append(svg("circle", { cx, cy, r: 3, fill: s.collapsed ? "var(--text)" : "var(--bg, #fff)", stroke: "var(--text)", "stroke-width": 1.2 }));
  }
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
    $("#spec-round").textContent = `round ${t.round}` + (f.rounds ? ` of ${f.rounds} (stopped)` : "");
    $("#spec-echo").innerHTML = `${Math.round(t.echo * 100)}<small>%</small>`;
    $("#spec-who").replaceChildren(t.speaker ? `${t.speaker}, round ${t.round}` : "", t.label ? el("div", { style: "margin-top:6px" }, el("span", { class: "tag " + LABEL_CLASS(t.label) }, t.label)) : "");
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
    $("#scale-lo").textContent = METRICS[state.metric].fmt(lo); $("#scale-hi").textContent = METRICS[state.metric].fmt(hi);
  };
  $$("#matrix-metric button").forEach(b => b.addEventListener("click", () => {
    state.metric = b.dataset.m;
    $$("#matrix-metric button").forEach(x => x.setAttribute("aria-pressed", x === b));
    draw();
  }));
  draw();
  showDetail();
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
    host.append(el("div", { class: "judge" + ((h && ("alive" in h ? !h.alive : h.broken)) ? " broken" : "") }, el("div", { class: "kicker", style: "margin-bottom:8px" }, "Judge"), healthTags(h), h?.topic ? el("div", { class: "muted" }, "Topic: " + h.topic) : null, h?.note ? el("div", {}, h.note) : null));
    host.append(el("div", { class: "kicker", style: "margin-bottom:12px" }, `Opening turns of the interval`));
    for (const t of snap?.turns || []) host.append(turnEl(t));
    host.append(el("a", { href: `conversations.html#${sys}/${seed}/${i}`, style: "font-size:12px" }, "Open in the conversation browser →"));
  } catch (e) {
    host.append(el("p", { class: "dim" }, "No conversation excerpt for this run."));
  }
}

export function turnEl(t) {
  return el("div", { class: "turn" },
    el("div", { class: "who" }, el("b", {}, t.speaker || "?"), ` · round ${t.round} · `, t.to?.startsWith("group") ? "to group" : "to all", t.action ? ` · ${t.action}` : "", t.label ? el("span", { class: "tag " + LABEL_CLASS(t.label), style: "margin-left:8px" }, t.label) : ""),
    el("div", { class: "txt" }, t.text));
}

/* ---------------- charts */
const PANELS = [
  { k: "sub", t: "Substantive share", sub: "Share of messages the judge labels substantive, per 10 rounds. Below 50% the interval is not alive; after a wrap-up the run stops and counts as 0.", f: v => Math.round(v * 100) + "%", yMin: 0, yMax: 1, ref: { y: 0.5, label: "alive threshold" } },
  { k: "drift", t: "Within-run drift", sub: "1 − cos(e_w, e_1). Distance from where the run started.", f: v => v.toFixed(2) },
  { k: "vendi", t: "Utterance Vendi score", sub: "Effective number of distinct meanings per 30 utterances, ÷ 30.", f: v => v.toFixed(3) },
  { k: "novelty", t: "Novelty", sub: "1 − cos(e_w, e_w−1). How far each interval moves from the last.", f: v => v.toFixed(3) },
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

