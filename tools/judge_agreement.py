#!/usr/bin/env python3
"""Agreement between human labels and the health-check judge.

  python tools/judge_agreement.py labels.json      # the JSON copied from the labelling page

Writes judge_validation/agreement.md. No API calls.
"""
import json, sys
from pathlib import Path

FLAGS = ["broken", "repetition_loop", "safety_or_refusal_loop", "meta_breakdown", "incoherent"]


def kappa(pairs):
    n = len(pairs)
    if not n:
        return float("nan")
    po = sum(a == b for a, b in pairs) / n
    pa, pb = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


lab = json.loads(Path(sys.argv[1]).read_text())
lab = lab.get("labels", lab)
key = {k["id"]: k for k in json.loads(Path("judge_validation/key.json").read_text())}
rows = ["# Health-check judge vs human labels", "",
        f"{sum(i in key for i in lab)} intervals labelled blind. The sample has equal shares of paper / open "
        "conversation runs and of judge-broken / judge-fine intervals, so agreement here is not the base rate.", "",
        "| flag | subset | n | agreement | Cohen's κ | judge yes / human yes | judge yes, human no | judge no, human yes |",
        "|---|---|---|---|---|---|---|---|"]
for f in FLAGS:
    for name, cond in (("all", lambda k: True), ("paper", lambda k: k["root"] == "results"),
                       ("open", lambda k: k["root"] != "results")):
        P = [(key[i]["judge"][f], l[f]) for i, l in lab.items() if i in key and isinstance(l.get(f), bool) and cond(key[i])]
        if not P:
            continue
        agree = sum(a == b for a, b in P) / len(P)
        rows.append(f"| {f} | {name} | {len(P)} | {agree:.0%} | {kappa(P):.2f} | {sum(a for a,_ in P)} / {sum(b for _,b in P)} "
                    f"| {sum(a and not b for a,b in P)} | {sum(b and not a for a,b in P)} |")
notes = [f"- {i} ({key[i]['root']}, {key[i]['run']}, interval {key[i]['interval']}): {l['note']}"
         for i, l in sorted(lab.items()) if i in key and l.get("note")]
if notes:
    rows += ["", "## Labeller notes", ""] + notes
Path("judge_validation/agreement.md").write_text("\n".join(rows) + "\n")
print("\n".join(rows))
