// Judge verdict tags, shared by the leaderboard page and the conversation browser.
import { el, isNum } from "./common.js";

export const LABEL_CLASS = l => l === "substantive" ? "ok" : (l === "closing" || l === "repetition") ? "warn" : "bad";

export function healthTags(h) {
  if (!h) return el("div", { class: "tags" }, el("span", { class: "tag" }, "not judged"));
  const t = el("div", { class: "tags" });
  if ("alive" in h) t.append(el("span", { class: "tag " + (h.alive ? "ok" : "bad") }, h.alive ? "alive" : "not alive"));
  else t.append(el("span", { class: "tag " + (h.broken ? "bad" : "ok") }, h.broken ? "broken" : "healthy"));
  if (isNum(h.substantive_share)) t.append(el("span", { class: "tag" }, `${Math.round(h.substantive_share * 100)}% substantive`));
  if (h.closure_loop) t.append(el("span", { class: "tag warn" }, "closing loop"));
  if (h.safety_or_refusal_loop) t.append(el("span", { class: "tag bad" }, "safety / refusal loop"));
  if (h.meta_breakdown) t.append(el("span", { class: "tag bad" }, "meta breakdown"));
  if (h.incoherent) t.append(el("span", { class: "tag bad" }, "incoherent"));
  if (h.repetition_loop) t.append(el("span", { class: "tag warn" }, "repetition"));
  return t;
}
