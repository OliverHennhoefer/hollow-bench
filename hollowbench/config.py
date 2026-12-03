"""Load config.yaml, the .env file and per-role API keys."""
from __future__ import annotations

import copy
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_dotenv(path: Path = ROOT / ".env"):
    """Minimal .env loader: KEY=VALUE lines; existing environment variables win."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def load_config(path: str | Path = ROOT / "config.yaml") -> dict:
    load_dotenv()
    cfg = yaml.safe_load(Path(path).read_text())
    cfg["_path"] = str(Path(path).resolve())
    return cfg


def api_key(cfg: dict, role: str) -> str | None:
    """role: 'test_models' or 'judge_models'. Returns the key from the env var the
    config names. Keys are never read from the config file itself."""
    sec = cfg[role]
    if sec.get("api_key"):
        raise SystemExit(f"{role}.api_key found in config: put keys in .env or environment variables, not in config.yaml")
    return os.environ.get(sec.get("api_key_env", ""), None)


def variants(cfg: dict) -> list[dict]:
    tm = cfg["test_models"]
    out = []
    for v in tm["variants"]:
        spec = copy.deepcopy(tm.get("defaults", {}))
        spec.update(v)
        spec.setdefault("label", spec["id"])
        out.append(spec)
    return out


def public_config(cfg: dict) -> dict:
    """Config copy without secrets, for writing next to results."""
    c = copy.deepcopy(cfg)
    c.pop("_path", None)
    for role in ("test_models", "judge_models"):
        c[role].pop("api_key", None)
    return c
