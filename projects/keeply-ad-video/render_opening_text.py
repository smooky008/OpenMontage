#!/usr/bin/env python3
"""
Render opening text overlay as a single transparent PNG.
Composited in apply_text_overlays.py via alpha fade (same approach as VO subtitles).
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

HTML_FILE = Path("/home/user/OpenMontage/projects/keeply-ad-video/assets/video/opening_text.html")
OUTPUT    = Path("/home/user/OpenMontage/projects/keeply-ad-video/assets/video/opening_text_overlay.png")

print("Rendering opening text overlay PNG at 3840x2160...")

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path="/opt/pw-browsers/chromium",
        args=["--no-sandbox", "--disable-dev-shm-usage"]
    )
    page = browser.new_page(viewport={"width": 3840, "height": 2160})
    page.goto(f"file://{HTML_FILE.absolute()}")
    page.wait_for_timeout(200)

    page.screenshot(path=str(OUTPUT), type="png", omit_background=True)
    browser.close()

size_kb = OUTPUT.stat().st_size // 1024
print(f"✓ opening_text_overlay.png  {size_kb}KB  ({OUTPUT})")
