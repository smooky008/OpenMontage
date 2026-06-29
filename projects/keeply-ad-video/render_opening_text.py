#!/usr/bin/env python3
"""Render opening text overlay (Your Home. Our Mission.) to PNG frames, then encode."""
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

FRAMES_DIR = Path("/home/user/OpenMontage/projects/keeply-ad-video/assets/video/opening_text_frames")
FRAMES_DIR.mkdir(parents=True, exist_ok=True)
HTML_FILE  = Path("/home/user/OpenMontage/projects/keeply-ad-video/assets/video/opening_text.html")
OUTPUT     = Path("/home/user/OpenMontage/projects/keeply-ad-video/assets/video/opening_text_overlay.mp4")

DURATION = 9.0   # covers glasses + gloves clips (~9.5s combined)
FPS      = 30
TOTAL    = int(DURATION * FPS)  # 270 frames

print(f"Rendering {TOTAL} frames for opening text overlay...")

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path="/opt/pw-browsers/chromium",
        args=["--no-sandbox", "--disable-dev-shm-usage"]
    )
    # Transparent background
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.goto(f"file://{HTML_FILE.absolute()}")
    page.wait_for_timeout(300)

    for i in range(TOTAL):
        t_ms = int((i / FPS) * 1000)
        page.evaluate(f"""
            document.getAnimations().forEach(a => {{ a.currentTime = {t_ms}; }});
        """)
        path = FRAMES_DIR / f"frame_{i:04d}.png"
        page.screenshot(path=str(path), type="png")
        if i % 60 == 0:
            print(f"  Frame {i}/{TOTAL} ({t_ms}ms)")

    browser.close()

print("Encoding opening text overlay...")
# Encode with black = transparent via screen blend — black bg, white/orange text
# We use yuva420p so we can carry alpha, but since the source has transparent body
# the actual PNG should have alpha. Let's encode to webm/vp9 for alpha support.
# Then overlay will use alpha compositing.

# Actually, since body bg is transparent (not black), Chromium will render PNG with alpha.
# Encode to webm VP9 with alpha channel.
cmd = [
    "ffmpeg", "-y",
    "-framerate", str(FPS),
    "-i", str(FRAMES_DIR / "frame_%04d.png"),
    "-c:v", "libvpx-vp9",
    "-pix_fmt", "yuva420p",
    "-b:v", "2M",
    str(OUTPUT.with_suffix(".webm"))
]
r = subprocess.run(cmd, capture_output=True, text=True)
if r.returncode != 0:
    print("VP9 encode error:", r.stderr[-300:])
    # Fallback: encode as ProRes 4444 (supports alpha)
    cmd2 = [
        "ffmpeg", "-y",
        "-framerate", str(FPS),
        "-i", str(FRAMES_DIR / "frame_%04d.png"),
        "-c:v", "prores_ks",
        "-profile:v", "4444",
        "-pix_fmt", "yuva444p10le",
        str(OUTPUT.with_suffix(".mov"))
    ]
    r2 = subprocess.run(cmd2, capture_output=True, text=True)
    if r2.returncode != 0:
        print("ProRes encode error:", r2.stderr[-300:])
    else:
        print(f"Opening text overlay (ProRes): {OUTPUT.with_suffix('.mov')}")
else:
    print(f"Opening text overlay: {OUTPUT.with_suffix('.webm')}")
