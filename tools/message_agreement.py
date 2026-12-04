#!/usr/bin/env python3
"""Agreement between human and judge per-message labels.
  python tools/message_agreement.py labels.json   # JSON copied from the labelling page
Writes judge_validation/message_agreement.md. No API calls."""
import json, sys
from collections import Counter
from pathlib import Path

CATS = ["substantive", "closing", "repetition", "other"]
norm = lambda l: l if l in CATS[:3] else "other"
lab = json.loads(Path(sys.argv[1]).read_text()); lab = lab.get("labels", lab)
key = {k["id"]: k for k in json.loads(Path("judge_validation/messages_key.json").read_text())}
P = [(norm(key[i]["judge"]), l) for i, l in lab.items() if i in key]


def kappa(pairs, cats):
    n = len(pairs); po = sum(a == b for a, b in pairs) / n
    pa, pb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(pa[c] * pb[c] for c in cats) / n ** 2
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


bin_ = lambda x: x == "substantive"
B = [(bin_(a), bin_(b)) for a, b in P]
rows = ["# Per-message judge vs human labels", "",
        f"{len(P)} messages, sampled by judge label (not the base rate). Judge meta/refusal/incoherent are merged into 'other'.", "",
        f"- Four categories: agreement {sum(a == b for a, b in P) / len(P):.0%}, Cohen's κ {kappa(P, CATS):.2f}",
        f"- Substantive vs not (what decides alive rounds): agreement {sum(a == b for a, b in B) / len(B):.0%}, "
        f"κ {kappa(B, [True, False]):.2f}", "", "Confusion (rows: judge, columns: human)", "",
        "| judge \\ human | " + " | ".join(CATS) + " |", "|---|" + "---|" * len(CATS)]
for c in CATS:
    rows.append(f"| {c} | " + " | ".join(str(sum(1 for a, b in P if a == c and b == d)) for d in CATS) + " |")
Path("judge_validation/message_agreement.md").write_text("\n".join(rows) + "\n")
print("\n".join(rows))
