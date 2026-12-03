// Small SVG line chart with min–max bands, direct end labels and a crosshair tooltip.
import { svg, isNum, tooltip, esc } from "./common.js";

function niceTicks(lo, hi, n = 4) {
  const span = hi - lo || 1;
  const step0 = span / n, mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map(s => s * mag).find(s => span / s <= n) || step0;
  const ticks = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-12; v += step) ticks.push(+v.toFixed(10));
  return ticks;
}

/**
 * series: [{id,label,color,mean:[...],min:[...],max:[...]}], x = (i+1)*xStep
 * opts: {xStep, fmt, refLine:{y,label}, yMin, yMax, height}
 */
export function lineChart(host, series, opts = {}) {
  const W = 560, H = opts.height || 250, m = { l: 44, r: 112, t: 10, b: 28 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const fmt = opts.fmt || (v => v.toFixed(3));
  const n = Math.max(0, ...series.map(s => s.mean.length));
  const vals = series.flatMap(s => [...s.mean, ...(s.min || []), ...(s.max || [])]).filter(isNum);
  if (opts.refLine) vals.push(opts.refLine.y);
  let lo = opts.yMin ?? Math.min(...vals), hi = opts.yMax ?? Math.max(...vals);
  if (!vals.length) { lo = 0; hi = 1; }
  const pad = (hi - lo) * 0.08 || 0.01;
  if (opts.yMin === undefined) lo -= pad;
  if (opts.yMax === undefined) hi += pad;
  const ticks = niceTicks(lo, hi);
  lo = Math.min(lo, ticks[0]); hi = Math.max(hi, ticks[ticks.length - 1]);
  const xStep = opts.xStep || 10;
  const X = i => m.l + (n <= 1 ? 0 : (i / (n - 1)) * iw);
  const Y = v => m.t + ih - ((v - lo) / (hi - lo)) * ih;

  const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": opts.aria || "line chart" });
  const g = svg("g", { class: "axis" });
  for (const t of ticks) {
    g.append(svg("line", { class: "gridline", x1: m.l, x2: m.l + iw, y1: Y(t), y2: Y(t) }));
    g.append(svg("text", { x: m.l - 8, y: Y(t) + 3, "text-anchor": "end" }, fmt(t)));
  }
  const xt = [0, Math.floor((n - 1) / 4), Math.floor((n - 1) / 2), Math.floor(3 * (n - 1) / 4), n - 1].filter((v, i, a) => v >= 0 && a.indexOf(v) === i);
  for (const i of xt) {
    const last = i === n - 1;
    g.append(svg("text", { x: X(i), y: H - 8, "text-anchor": last ? "end" : "middle", dx: last ? 6 : 0 }, String((i + 1) * xStep) + (last ? " rounds" : "")));
  }
  root.append(g);

  if (opts.refLine) {
    root.append(svg("line", { x1: m.l, x2: m.l + iw, y1: Y(opts.refLine.y), y2: Y(opts.refLine.y), stroke: "var(--text-3)", "stroke-dasharray": "3 4" }));
    root.append(svg("text", { x: m.l + 4, y: Y(opts.refLine.y) - 5, fill: "var(--text-3)", "font-size": 10, "font-family": "var(--mono)" }, opts.refLine.label));
  }

  const path = arr => {
    let d = "", pen = false;
    arr.forEach((v, i) => { if (isNum(v)) { d += (pen ? "L" : "M") + X(i).toFixed(1) + "," + Y(v).toFixed(1); pen = true; } else pen = false; });
    return d;
  };
  for (const s of series) {
    if (s.min && s.max && s.min.some(isNum)) {
      let up = "", down = "";
      const idx = s.min.map((v, i) => i).filter(i => isNum(s.min[i]) && isNum(s.max[i]));
      if (idx.length > 1) {
        up = idx.map((i, k) => (k ? "L" : "M") + X(i).toFixed(1) + "," + Y(s.max[i]).toFixed(1)).join("");
        down = idx.slice().reverse().map(i => "L" + X(i).toFixed(1) + "," + Y(s.min[i]).toFixed(1)).join("");
        root.append(svg("path", { d: up + down + "Z", fill: s.color, opacity: 0.09 }));
      }
    }
  }
  for (const s of series) {
    root.append(svg("path", { d: path(s.mean), fill: "none", stroke: "var(--surface-1)", "stroke-width": 4, "stroke-linejoin": "round" }));
    root.append(svg("path", { d: path(s.mean), fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
  }
  // direct end labels, nudged apart
  const ends = series.map(s => {
    let i = s.mean.length - 1; while (i >= 0 && !isNum(s.mean[i])) i--;
    return i < 0 ? null : { s, i, y: Y(s.mean[i]) };
  }).filter(Boolean).sort((a, b) => a.y - b.y);
  for (let k = 1; k < ends.length; k++) if (ends[k].y - ends[k - 1].y < 12) ends[k].y = ends[k - 1].y + 12;
  for (const e of ends) {
    root.append(svg("circle", { cx: X(e.i), cy: Y(e.s.mean[e.i]), r: 3, fill: e.s.color, stroke: "var(--surface-1)", "stroke-width": 2 }));
    root.append(svg("text", { x: X(e.i) + 8, y: e.y + 3, fill: "var(--text-2)", "font-size": 10, "font-family": "var(--mono)" }, e.s.short || e.s.label));
  }

  // crosshair
  const cross = svg("line", { y1: m.t, y2: m.t + ih, stroke: "var(--text-3)", "stroke-width": 1, opacity: 0 });
  const dots = svg("g", { opacity: 0 });
  root.append(cross, dots);
  const hit = svg("rect", { x: m.l, y: m.t, width: iw, height: ih, fill: "transparent" });
  root.append(hit);
  const tt = tooltip();
  const at = ev => {
    const pt = root.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
    const p = pt.matrixTransform(root.getScreenCTM().inverse());
    return Math.max(0, Math.min(n - 1, Math.round(((p.x - m.l) / iw) * (n - 1))));
  };
  hit.addEventListener("pointermove", ev => {
    const i = at(ev);
    cross.setAttribute("x1", X(i)); cross.setAttribute("x2", X(i)); cross.setAttribute("opacity", 0.6);
    dots.replaceChildren(...series.filter(s => isNum(s.mean[i])).map(s => svg("circle", { cx: X(i), cy: Y(s.mean[i]), r: 4, fill: s.color, stroke: "var(--surface-1)", "stroke-width": 2 })));
    dots.setAttribute("opacity", 1);
    const rows = series.slice().sort((a, b) => (b.mean[i] ?? -1e9) - (a.mean[i] ?? -1e9)).map(s =>
      `<div class="tt-r"><span><i class="sw" style="background:${s.color}"></i>${esc(s.label)}</span><span class="num">${isNum(s.mean[i]) ? fmt(s.mean[i]) : "–"}</span></div>`).join("");
    tt.show(`<div class="tt-h">rounds ${i * xStep + 1}–${(i + 1) * xStep}</div>${rows}`, ev.clientX, ev.clientY);
  });
  hit.addEventListener("pointerleave", () => { cross.setAttribute("opacity", 0); dots.setAttribute("opacity", 0); tt.hide(); });
  host.replaceChildren(root);
}
