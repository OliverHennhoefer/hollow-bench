import { $, initChrome, fmt } from "./common.js";

const meta = await initChrome();
if (meta) {
  if (meta.agent_prompt) $("#agent-prompt").textContent = meta.agent_prompt;
  else $("#agent-prompt").textContent = "(prompt template not included in this data build)";
  for (const k of ["drift", "cross", "vendi", "novelty"]) if (meta.weights?.[k] !== undefined) $("#w-" + k).textContent = meta.weights[k];
  const r = meta.reference || {};
  $("#ref-anchors").textContent = `document distance ${fmt(r.doc_distance, 3)}, Vendi ${fmt(r.vendi, 3)}`;
  const v = meta.validation;
  if (v && v.spearman_distance_vs_meaning_similarity !== undefined) {
    $("#validation-text").textContent += ` On ${v.n_pairs} pairs, the current embedder reaches Spearman ρ = ${fmt(v.spearman_distance_vs_meaning_similarity, 2)} against judged meaning similarity` +
      (v.spearman_distance_vs_topic_overlap !== undefined ? ` and ρ = ${fmt(v.spearman_distance_vs_topic_overlap, 2)} against topic overlap` : "") + ". Negative is the expected direction: larger distance, less similar meaning.";
  }
}
