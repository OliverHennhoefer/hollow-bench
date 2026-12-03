"""Two long texts with identical first 512 tokens and different endings must embed differently."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from hollowbench.config import load_config
from hollowbench.embed import get_embedder

emb = get_embedder(load_config())
head = " ".join(["The agents keep building a lantern made of light and talking about it."] * 60)
a = head + " " + " ".join(["They then argue about tax law, stock markets and interest rates."] * 40)
b = head + " " + " ".join(["They then cook pasta, bake bread and discuss recipes for soup."] * 40)
A, B, H = emb.embed([a, b, head])
print("cos(a,b) =", round(float(A @ B), 4), " cos(a,head) =", round(float(A @ H), 4))
assert float(A @ B) < 0.99, "endings ignored: long texts are being truncated"
print("ok")
