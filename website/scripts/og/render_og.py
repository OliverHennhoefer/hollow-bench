#!/usr/bin/env python3
"""Render the social preview card (1200x630) from scripts/og/og.html to site/og-image.png.
Needs: pip install playwright && playwright install chromium."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright
ROOT = Path(__file__).resolve().parents[2]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1200, "height": 630})
        await pg.goto((ROOT / "scripts/og/og.html").as_uri()); await pg.wait_for_timeout(400)
        await pg.screenshot(path=str(ROOT / "site/og-image.png"))
        await b.close()
asyncio.run(main())
