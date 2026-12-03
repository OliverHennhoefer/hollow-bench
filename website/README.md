# HollowBench website

Static site for the HollowBench leaderboard: leaderboard, collapse matrix, trajectory charts,
conversation browser and methodology. Plain HTML, CSS and ES modules. No framework, no npm,
no build tooling beyond two standard-library Python scripts. Deploys to GitHub Pages as-is.

> The name appears in exactly one place, `site.json` (`name`, `score_name`). Change it there
> and run `python scripts/build_pages.py`.

## Layout

```
site.json                  name of the benchmark and its score, optional repo URL
templates/
  partials/                head, header (nav + status banner), footer
  pages/                   index, conversations, methodology (with {{NAME}} tokens)
scripts/
  build_pages.py           templates -> site/*.html, applies site.json
  build_data.py            benchmark results -> site/data/*.json
site/                      the deployable site (what GitHub Pages serves)
  index.html  conversations.html  methodology.html
  assets/css/style.css
  assets/js/               common.js, charts.js, matrix.js, index.js, conversations.js, methodology.js
  data/                    generated JSON (+ hand-written findings.json)
.github/workflows/pages.yml  GitHub Actions deploy to Pages
```

Edit `templates/`, not `site/*.html`: the HTML in `site/` is regenerated.

## Updating the data

The site reads only `site/data/`. Generate it from a benchmark results folder (the one with
`metrics.json` and `runs/<system>/seed<k>/`), after `make_leaderboard.py` and `judge_quality.py`
have run:

```bash
# final v0.2 results
python scripts/build_data.py --results ../results --version v0.2 --status final \
    --label "v0.2 rerun (3 Dec 2026)"

# what is deployed now: v0.1 results, marked preliminary
python scripts/build_data.py --results ../hollowbench/results --version v0.1 --status preliminary \
    --note "These are v0.1 results ... will replace them."
```

`--status preliminary` or `placeholder` shows a hatched banner on every page with the `--note`
text; `final` hides it. Weights shown on the methodology page come from `--weights`
(default `{"drift":0.4,"cross":0.3,"vendi":0.2,"novelty":0.1}`); keep them in sync with
`config.yaml`.

What it writes:

| file | contents |
|---|---|
| `meta.json` | version, status banner, rounds, agents, embedder, reference scale (unrelated-text ceiling), agent prompt, embedder validation |
| `leaderboard.json` | one row per system: score, SE, raw score, late-half metrics, broken and repetition rates, thinking tokens, cost |
| `trajectories.json` | per system: mean/min/max curves per interval; per run: drift, novelty, Vendi, vocabulary, health flags |
| `runs/<system>__seed<k>.json` | first three turns of every 10-round interval (~900 chars each) and the health judge's verdict |

`data/findings.json` is hand-written and keyed by version; the Findings section only appears
when an entry for the current `meta.json` version exists. Add a `"v0.2"` entry with the new
findings when the results are final.

The script reads every field defensively, so newer `metrics.json` fields (for example a
confidence interval or clip rate) can be added without breaking older data.

## Preview locally

ES modules and `fetch` need HTTP, so `file://` will not work:

```bash
cd site && python -m http.server 8000   # open http://localhost:8000
```

## Deploy to GitHub Pages

1. Create the repository and push this folder (either as the repo root, or move
   `.github/workflows/pages.yml` to the repo root and adjust the `path:` and script paths).
2. In the repository: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Push to `main` (or run the workflow by hand). The workflow re-renders the HTML from
   `site.json` and uploads `site/` to Pages.
4. Optional: if the repo also contains the benchmark results, set the repository variables
   `RESULTS_DIR` (e.g. `results`) and `DATA_VERSION` to rebuild `site/data/` on every deploy.

All links are relative, so the site works both at `https://<user>.github.io/<repo>/` and on a
custom domain (add a `site/CNAME` file for the latter). Fonts load from Google Fonts with
system fallbacks.

## Logo and icons

- `site/assets/brand/`: `logo-inline.svg` (primary: triangle + "HollowBench" in one row),
  `mark.svg` (the hollow triangle alone), `logo-lockup.svg` (stacked "Hollow / Bench", secondary),
  white versions for dark backgrounds, and two unused alternates in `alternates/`.
- `site/favicon.svg` (adapts to dark browser tabs), `favicon.ico` (16/32/48), `apple-touch-icon.png`
  (180), `icon-192.png`, `icon-512.png`, `site.webmanifest`.
- `site/og-image.png` (1200×630 social preview card; Open Graph and Twitter tags are in
  `templates/partials/head.html` and use `site_url` from `site.json`). Regenerate it with
  `python scripts/og/render_og.py` after editing `scripts/og/og.html`.
- `scripts/make_logo.py` regenerates the SVGs (the wordmark is outlined Inter Display SemiBold).
  The logo files spell the name, so rerun it if the name changes.

## Design notes

The visual language comes from the benchmark's own finding: language that keeps its shape
while the meaning drains out of it.

- **Hollow type.** Outlined (stroked, unfilled) letterforms mark emptiness: the headline's second
  clause, the big numerals, and, in the hero, every word that repeats a phrase already said
  earlier in the run.
- **The specimen (hero).** Real turns from one run, round 1 to 200. Words inside a reused
  three-word phrase are drawn hollow, with the run's echo curve underneath. Built from
  `data/featured.json` (choose the run with `build_data.py --featured <system>/<seed>`).
  Echo is a lexical illustration and is not part of the score.
- **Shells.** A score or metric is a ring with a filled core whose area is the value. On the
  leaderboard the disc area is the score on the 0–100 scale; in the collapse field each
  10-round interval is a shell, and broken intervals are red dashed rings with a cross
  (never colour alone).
- **Palette.** Light and monochrome: white, near-black (#1d1d1f) and Apple-style greys. Colour is
  reserved for data: system colours are a validated categorical palette (light mode), fixed per
  entry in config order; red only marks broken intervals.
- **Type.** The system sans (SF Pro on Apple devices, Inter elsewhere) for headings and text, a
  monospace (SF Mono / JetBrains Mono) for labels and numbers.
