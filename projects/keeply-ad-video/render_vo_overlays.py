#!/usr/bin/env python3
"""
Render VO subtitle overlays as transparent 4K PNGs using Playwright.
Style: white fat uppercase text with orange stroke, centered, lower third.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

PROJECT = Path("/home/user/OpenMontage/projects/keeply-ad-video")
OUT_DIR = PROJECT / "assets/video/vo_overlays"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# (index, line1_html, line2_html)
VO_SUBTITLES = [
    (1, "YOUR HOME, YOUR PROPERTY,",  "YOUR STANDARDS."),
    (2, 'AT <span class="accent">KEEPLY</span>, WE BRING', "THE WHOLE TEAM."),
    (3, "KITCHENS TO GARDENS —",      "INSIDE AND OUT."),
    (4, '<span class="accent">KEEPLY</span>.',  "CARE MADE SIMPLE."),
]

HTML_TEMPLATE = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{
  width: 3840px; height: 2160px;
  background: transparent;
  overflow: hidden;
  font-family: 'FreeSans', 'FreeSansBold', 'DejaVu Sans', Arial, sans-serif;
}}
.wrap {{
  position: absolute;
  bottom: 150px;
  left: 0;
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}}
.line {{
  font-size: 105px;
  font-weight: bold;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #ffffff;
  -webkit-text-stroke: 6px #f88f2a;
  paint-order: stroke fill;
  text-align: center;
  white-space: nowrap;
  display: block;
}}
.line .accent {{
  color: #f88f2a;
  -webkit-text-stroke: 0;
}}
.divider {{
  width: 100px;
  height: 4px;
  background: #f88f2a;
  border-radius: 2px;
  margin-top: 4px;
}}
</style>
</head>
<body>
<div class="wrap">
  <div class="line">{line1}</div>
  {line2_html}
  <div class="divider"></div>
</div>
</body>
</html>"""

print("Rendering VO subtitle PNGs at 3840x2160 (transparent RGBA)...")

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path="/opt/pw-browsers/chromium",
        args=["--no-sandbox", "--disable-dev-shm-usage"]
    )
    page = browser.new_page(viewport={"width": 3840, "height": 2160})

    for idx, line1, line2 in VO_SUBTITLES:
        line2_html = f'<div class="line">{line2}</div>' if line2 else ""
        html = HTML_TEMPLATE.format(line1=line1, line2_html=line2_html)

        page.set_content(html)
        page.wait_for_timeout(150)

        out_path = OUT_DIR / f"vo_{idx}.png"
        page.screenshot(path=str(out_path), type="png", omit_background=True)
        size_kb = out_path.stat().st_size // 1024
        print(f"  vo_{idx}.png  {size_kb}KB")

    browser.close()

print(f"\nSaved to: {OUT_DIR}")
