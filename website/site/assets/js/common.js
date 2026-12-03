// Shared helpers for every page. No dependencies, no build step.
export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const cache = new Map();
export async function getJSON(path) {
  if (!cache.has(path)) {
    cache.set(path, fetch(path, { cache: "no-cache" }).then(r => {
      if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
      return r.json();
    }));
  }
  return cache.get(path);
}

export const isNum = v => typeof v === "number" && Number.isFinite(v);
export const fmt = (v, d = 2) => isNum(v) ? v.toFixed(d) : "–";
export const pct = (v, d = 0) => isNum(v) ? (v * 100).toFixed(d) + "%" : "–";
export const kfmt = v => !isNum(v) ? "–" : v >= 1e6 ? (v / 1e6).toFixed(1) + "M" : v >= 1e3 ? Math.round(v / 1e3) + "k" : String(Math.round(v));
export const usd = (v, d = 2) => isNum(v) ? "$" + v.toFixed(d) : "–";
export const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k === "html") n.innerHTML = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (v !== undefined && v !== null && v !== false) n.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c !== null && c !== undefined) n.append(c.nodeType ? c : document.createTextNode(c));
  return n;
}

const SVGNS = "http://www.w3.org/2000/svg";
export function svg(tag, attrs = {}, ...kids) {
  const n = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null) n.setAttribute(k, v);
  for (const c of kids.flat()) if (c) n.append(c.nodeType ? c : document.createTextNode(c));
  return n;
}

// One floating tooltip shared by every chart on a page.
let tip;
export function tooltip() {
  if (!tip) { tip = el("div", { class: "tooltip", role: "status" }); document.body.append(tip); }
  return {
    show(html, x, y) {
      tip.innerHTML = html; tip.style.display = "block";
      const r = tip.getBoundingClientRect();
      let left = x + 16, top = y + 16;
      if (left + r.width > innerWidth - 8) left = x - r.width - 16;
      if (top + r.height > innerHeight - 8) top = y - r.height - 16;
      tip.style.left = Math.max(8, left) + "px"; tip.style.top = Math.max(8, top) + "px";
    },
    hide() { tip.style.display = "none"; },
  };
}

// Version badge, status banner and footer stamp, from data/meta.json.
export async function initChrome() {
  try {
    const meta = await getJSON("data/meta.json");
    const b = $("#banner");
    if (b) {
      b.dataset.status = meta.status;
      const label = { preliminary: "Preliminary data", placeholder: "Placeholder data", final: "" }[meta.status] || meta.status;
      $("#banner-label").textContent = label;
      $("#banner-text").textContent = meta.status_note || `Showing ${meta.version} results.`;
      $("#banner-text").title = $("#banner-text").textContent;
    }
    $$("[data-meta]").forEach(n => {
      const v = n.dataset.meta.split(".").reduce((o, k) => (o ?? {})[k], meta);
      n.textContent = v ?? "–";
    });
    return meta;
  } catch (e) {
    console.error(e);
    const b = $("#banner");
    if (b) { b.dataset.status = "placeholder"; $("#banner-label").textContent = "No data"; $("#banner-text").textContent = "data/meta.json could not be loaded. Run scripts/build_data.py, and serve the site over HTTP rather than file://."; }
    return null;
  }
}

// Sequential ramp for magnitude on the dark surface: near-surface navy -> pale blue.
const RAMP = ["#14213a", "#0f4a96", "#1b64be", "#257de0", "#519ced", "#84b9f3", "#b6d5f8", "#e3f0fe"];
const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
export function seq(t) {
  if (!isNum(t)) return "#1a1c22";
  t = Math.min(1, Math.max(0, t)) * (RAMP.length - 1);
  const i = Math.min(RAMP.length - 2, Math.floor(t)), f = t - i;
  const a = hex(RAMP[i]), b = hex(RAMP[i + 1]);
  return "rgb(" + a.map((v, k) => Math.round(v + (b[k] - v) * f)).join(",") + ")";
}
export const RAMP_CSS = `linear-gradient(to right, ${RAMP.join(",")})`;
