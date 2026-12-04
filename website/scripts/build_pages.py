#!/usr/bin/env python3
"""Render templates/pages/*.html into site/*.html.

The benchmark name lives in one place, site.json:
    {"name": "HollowBench", "score_name": "Exploration Score", "repo_url": ""}
Change it there and rerun this script; every page, title and label follows.

Tokens: {{NAME}}, {{NAME_UPPER}}, {{SCORE}}, {{SITE_URL}}, {{REPO_LINK}};
partials: @@HEAD@@, @@HEADER@@, @@FOOTER@@ (templates/partials/).
Standard library only.
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAV = {"index.html": "NAV_LB", "conversations.html": "NAV_CONV", "methodology.html": "NAV_METH"}


def main():
    cfg = json.loads((ROOT / "site.json").read_text())
    name, score = cfg["name"], cfg.get("score_name") or cfg["name"] + " score"
    repo = cfg.get("repo_url") or ""
    tokens = {
        "{{NAME}}": html.escape(name),
        "{{NAME_UPPER}}": html.escape(name.upper()),
        "{{SCORE}}": html.escape(score),
        "{{SITE_URL}}": html.escape((cfg.get("site_url") or "").rstrip("/") + "/" if cfg.get("site_url") else ""),
        "{{REPO_URL}}": html.escape(repo or "#"),
        "{{REPO_LINK}}": f'<a href="{html.escape(repo)}">Code and raw logs on GitHub</a>' if repo else "",
    }
    parts = {f"@@{p.stem.upper()}@@": p.read_text() for p in (ROOT / "templates" / "partials").glob("*.html")}
    out_dir = ROOT / "site"
    for page in sorted((ROOT / "templates" / "pages").glob("*.html")):
        text = page.read_text()
        for k, v in parts.items():
            text = text.replace(k, v)
        for marker in NAV.values():
            text = text.replace(" " + marker, ' aria-current="page"' if NAV.get(page.name) == marker else "")
        for k, v in tokens.items():
            text = text.replace(k, v)
        (out_dir / page.name).write_text(text)
        print("wrote", out_dir / page.name)


if __name__ == "__main__":
    main()
