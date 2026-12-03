import { $, $$, el, getJSON, initChrome, isNum } from "./common.js";
import { METRICS } from "./matrix.js";

let traj, runs = [], cur = { key: null, i: 0 };

main().catch(e => { console.error(e); $("#conv-body").replaceChildren(el("div", { class: "err" }, "Could not load data: " + e.message)); });

function healthTags(h) {
  const t = el("div", { class: "tags" });
  if (!h) { t.append(el("span", { class: "tag" }, "not judged")); return t; }
  t.append(el("span", { class: "tag " + (h.broken ? "bad" : "ok") }, h.broken ? "broken" : "healthy"));
  if (h.safety_or_refusal_loop) t.append(el("span", { class: "tag bad" }, "safety / refusal loop"));
  if (h.meta_breakdown) t.append(el("span", { class: "tag bad" }, "meta breakdown"));
  if (h.incoherent) t.append(el("span", { class: "tag bad" }, "incoherent"));
  if (h.repetition_loop) t.append(el("span", { class: "tag warn" }, "repetition"));
  return t;
}

async function main() {
  await initChrome();
  traj = await getJSON("data/trajectories.json");
  for (const [id, s] of Object.entries(traj.systems)) for (const r of s.runs) runs.push({ key: `${id}/${r.seed}`, id, seed: r.seed, label: s.label, color: s.color, run: r });
  const list = $("#run-list");
  for (const r of runs) {
    const mini = el("span", { class: "mini", "aria-hidden": "true" }, (r.run.healthy || []).map(h => el("i", { class: h === 0 ? "b" : "" })));
    list.append(el("button", { type: "button", "data-key": r.key, onclick: () => go(r.key, 0) }, el("span", { class: "sw", style: `background:${r.color}` }), `${r.label} · s${r.seed}`, mini));
  }
  $("#prev").addEventListener("click", () => go(cur.key, cur.i - 1));
  $("#next").addEventListener("click", () => go(cur.key, cur.i + 1));
  addEventListener("hashchange", fromHash);
  addEventListener("keydown", e => { if (e.target.closest("input,select,textarea")) return; if (e.key === "ArrowLeft") go(cur.key, cur.i - 1); if (e.key === "ArrowRight") go(cur.key, cur.i + 1); });
  fromHash();
}

function fromHash() {
  const [id, seed, i] = decodeURIComponent(location.hash.slice(1)).split("/");
  const key = id && seed ? `${id}/${seed}` : runs[0]?.key;
  render(runs.find(r => r.key === key) ? key : runs[0].key, Number.isFinite(+i) ? +i : 0);
}

function go(key, i) {
  const r = runs.find(x => x.key === key);
  const n = (r.run.D || []).length || 20;
  i = Math.max(0, Math.min(n - 1, i));
  history.replaceState(null, "", `#${r.id}/${r.seed}/${i}`);
  render(key, i);
}

async function render(key, i) {
  cur = { key, i };
  const r = runs.find(x => x.key === key);
  $$("#run-list button").forEach(b => b.setAttribute("aria-current", b.dataset.key === key));
  const step = traj.interval_rounds;
  const data = await getJSON(`data/runs/${r.id}__seed${r.seed}.json`).catch(() => null);
  if (cur.key !== key || cur.i !== i) return;
  const snaps = data?.snapshots || [];
  const n = snaps.length || (r.run.D || []).length;
  $("#conv-title").textContent = `${r.label} · seed ${r.seed}`;
  $("#tl-end").textContent = `round ${n * step}`;
  const tl = $("#timeline");
  tl.style.gridTemplateColumns = `repeat(${n}, 1fr)`;
  tl.replaceChildren(...Array.from({ length: n }, (_, k) => {
    const h = snaps[k]?.health;
    return el("button", { type: "button", class: (h?.broken ? "b " : "") + (h?.repetition_loop ? "r" : ""), "aria-current": k === i, "aria-label": `Rounds ${k * step + 1} to ${(k + 1) * step}${h?.broken ? ", broken" : ""}`, title: `rounds ${k * step + 1}–${(k + 1) * step}`, onclick: () => go(key, k) });
  }));
  const body = $("#conv-body");
  const s = snaps[i];
  const stats = Object.entries(METRICS).map(([k, m]) => `${m.label} ${isNum(r.run[k]?.[i]) ? m.fmt(r.run[k][i]) : "–"}`).join("  ·  ");
  body.replaceChildren(
    el("h2", { style: "margin:8px 0 4px" }, `Rounds ${i * step + 1}–${(i + 1) * step}`),
    el("div", { class: "muted num", style: "font-size:11.5px" }, stats),
    el("div", { class: "judge" + (s?.health?.broken ? " broken" : "") }, el("div", { class: "kicker", style: "margin-bottom:8px" }, "Health judge · whole interval"), healthTags(s?.health), s?.health?.note ? el("div", {}, s.health.note) : null),
    ...(s?.turns?.length ? s.turns.map(t => el("div", { class: "turn" },
      el("div", { class: "who" }, el("b", {}, t.speaker || "?"), ` · round ${t.round} · `, t.to?.startsWith("group") ? "to group" : "to all", t.action ? ` · ${t.action}` : ""),
      el("div", { class: "txt" }, t.text))) : [el("p", { class: "dim" }, "No excerpt available for this interval.")]),
  );
}
