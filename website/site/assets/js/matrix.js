// Runs × intervals heat matrix. Shared by the hero and the interactive section.
import { svg, isNum, tooltip, esc, fmt } from "./common.js";

export const METRICS = {
  sub: { label: "Substantive", long: "Share of substantive messages (judge labels)", fmt: v => Math.round(v * 100) + "%" },
  vendi: { label: "Vendi", long: "Utterance Vendi score (÷ n)", fmt: v => v.toFixed(3) },
  div: { label: "Novelty", long: "Divergence from previous interval", fmt: v => v.toFixed(3) },
  D: { label: "Drift", long: "Drift from first interval", fmt: v => v.toFixed(3) },
};

export function rowsOf(traj, order) {
  const rows = [];
  for (const id of order) {
    const s = traj.systems[id];
    if (!s) continue;
    s.runs.forEach(r => rows.push({ sys: id, label: s.label, color: s.color, seed: r.seed, run: r }));
  }
  return rows;
}

function range(rows, metric) {
  if (metric === "sub") return [0, 1];
  const v = rows.flatMap(r => r.run[metric] || []).filter(isNum).sort((a, b) => a - b);
  if (!v.length) return [0, 1];
  const q = p => v[Math.min(v.length - 1, Math.max(0, Math.round(p * (v.length - 1))))];
  return [q(0.02), q(0.98)];
}

export function drawMatrix(host, rows, metric, opts = {}) {
  const n = Math.max(...rows.map(r => (r.run[metric] || []).length), 1);
  const compact = !!opts.compact;
  const labelW = compact ? 10 : 196, cw = compact ? 22 : 21, ch = compact ? 14 : 21, gap = 1, groupGap = compact ? 6 : 12, top = compact ? 0 : 18;
  const [lo, hi] = range(rows, metric);
  const norm = v => (v - lo) / (hi - lo || 1);
  let y = top, prev = null;
  const W = labelW + n * (cw + gap);
  const g = svg("g");
  const defs = svg("defs");
  const tt = tooltip();
  const cells = [];
  rows.forEach((r, ri) => {
    if (prev && prev !== r.sys) y += groupGap;
    if (prev !== r.sys) {
      const k = rows.filter(x => x.sys === r.sys).length;
      g.append(svg("rect", { x: compact ? 0 : 0, y, width: compact ? 4 : 3, height: k * (ch + gap) - gap, fill: r.color }));
      if (!compact) {
        const parts = r.label.split("·").map(t => t.trim());
        g.append(svg("text", { x: 12, y: y + 14, fill: "var(--text)", "font-size": 11, "font-family": "var(--mono)" }, parts[0]));
        if (parts[1]) g.append(svg("text", { x: 12, y: y + 13 + ch + gap, fill: "var(--text-2)", "font-size": 10.5, "font-family": "var(--mono)" }, parts.slice(1).join(" · ")));
      }
    }
    if (!compact) g.append(svg("text", { x: labelW - 8, y: y + 14, fill: "var(--text-3)", "font-size": 10, "font-family": "var(--mono)", "text-anchor": "end" }, "seed " + r.seed));
    const vals = r.run[metric] || [];
    const len = (r.run.healthy || vals).length || vals.length;
    for (let i = 0; i < n; i++) {
      if (len && i >= len) break; // the run stopped here
      const v = vals[i];
      const x = labelW + i * (cw + gap);
      const broken = r.run.healthy && r.run.healthy[i] === 0;
      const cx = x + cw / 2, cy = y + ch / 2, R = Math.min(cw, ch) / 2 - 1;
      const t = isNum(v) ? Math.min(1, Math.max(0, norm(v))) : null;
      const c = svg("g", { class: "cell", tabindex: compact ? undefined : 0, role: compact ? undefined : "button",
        "aria-label": compact ? undefined : `${r.label}, seed ${r.seed}, rounds ${i * 10 + 1} to ${(i + 1) * 10}, ${METRICS[metric].label} ${isNum(v) ? METRICS[metric].fmt(v) : "n/a"}${broken ? ", not alive" : ""}` });
      c.append(svg("rect", { x, y, width: cw, height: ch, fill: "transparent" }));
      c.append(svg("circle", { class: "ring", cx, cy, r: R, fill: "none", stroke: broken ? "#d70015" : "#1d1d1f", "stroke-opacity": broken ? 0.95 : 0.28, "stroke-dasharray": broken ? "2 2" : undefined }));
      if (t !== null) c.append(svg("circle", { cx, cy, r: Math.max(0.6, R * Math.sqrt(0.04 + 0.96 * t)), fill: broken ? "#d70015" : "#1d1d1f", "fill-opacity": broken ? 0.55 : 0.92 }));
      if (broken) c.append(svg("path", { d: `M${cx - 3},${cy - 3}l6,6M${cx + 3},${cy - 3}l-6,6`, stroke: "#ffffff", "stroke-width": 1.4 }));
      g.append(c);
      cells.push(c);
      const info = ev => {
        const step = opts.interval || 10;
        tt.show(`<div class="tt-h">${esc(r.label)} · seed ${esc(r.seed)}</div>
          <div class="tt-r"><span>rounds</span><span class="num">${i * step + 1}–${(i + 1) * step}</span></div>
          <div class="tt-r"><span>${METRICS[metric].label}</span><span class="num">${isNum(v) ? METRICS[metric].fmt(v) : "–"}</span></div>
          ${r.run.topics?.[i] ? `<div class="tt-note">${esc(r.run.topics[i])}</div>` : ""}
          ${broken ? '<div class="tt-note" style="color:#f0a0a0">Not alive: under half the messages substantive</div>' : ""}`, ev.clientX, ev.clientY);
      };
      c.addEventListener("pointermove", info);
      c.addEventListener("pointerleave", () => tt.hide());
      if (opts.onSelect) {
        const sel = () => { cells.forEach(k => k.classList.remove("sel")); c.classList.add("sel"); opts.onSelect(r, i); };
        c.addEventListener("click", sel);
        c.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); sel(); } });
        if (opts.selected && opts.selected.sys === r.sys && opts.selected.seed === r.seed && opts.selected.i === i) c.classList.add("sel");
      }
    }
    y += ch + gap;
    prev = r.sys;
  });
  if (!compact) {
    const step = opts.interval || 10;
    for (const i of [0, 4, 9, 14, 19].filter(i => i < n))
      g.append(svg("text", { x: labelW + i * (cw + gap) + cw / 2, y: 10, fill: "var(--text-3)", "font-size": 9.5, "font-family": "var(--mono)", "text-anchor": "middle" }, "r" + (i * step + 1)));
  }
  const H = y;
  host.replaceChildren(svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${METRICS[metric].long} per run and interval` }, defs, g));
  return { lo, hi };
}
