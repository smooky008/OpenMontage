#!/usr/bin/env python3
"""Render the brand end card HTML to video using Playwright screenshot-based approach."""
import os, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

FRAMES_DIR = Path("/home/user/OpenMontage/projects/keeply-ad-video/assets/video/endcard_frames")
FRAMES_DIR.mkdir(parents=True, exist_ok=True)

HTML_FILE = Path("/home/user/OpenMontage/projects/keeply-ad-video/assets/video/endcard.html")
OUTPUT_VIDEO = Path("/home/user/OpenMontage/projects/keeply-ad-video/assets/video/concat_ready/16_brand_endcard.mp4")

DURATION = 14.0  # seconds
FPS = 30
TOTAL_FRAMES = int(DURATION * FPS)  # 420 frames

print(f"Rendering {TOTAL_FRAMES} frames at {FPS}fps ({DURATION}s)...")

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path="/opt/pw-browsers/chromium",
        args=["--no-sandbox", "--disable-dev-shm-usage"]
    )
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.goto(f"file://{HTML_FILE.absolute()}")

    # Wait for page to load and animations to initialize
    page.wait_for_timeout(500)

    for frame_idx in range(TOTAL_FRAMES):
        t_ms = int((frame_idx / FPS) * 1000)
        # Jump to the exact time point in the animation
        page.evaluate(f"""
            document.getAnimations().forEach(a => {{
                a.currentTime = {t_ms};
            }});
        """)
        frame_path = FRAMES_DIR / f"frame_{frame_idx:04d}.jpg"
        page.screenshot(path=str(frame_path), type="jpeg", quality=92)
        if frame_idx % 60 == 0:
            print(f"  Frame {frame_idx}/{TOTAL_FRAMES} ({t_ms}ms)")

    browser.close()

print(f"Captured {TOTAL_FRAMES} frames. Encoding to MP4...")

cmd = [
    "ffmpeg", "-y",
    "-framerate", str(FPS),
    "-i", str(FRAMES_DIR / "frame_%04d.jpg"),
    "-vf", "format=yuv420p",
    "-c:v", "libx264",
    "-preset", "ultrafast",
    "-crf", "20",
    str(OUTPUT_VIDEO)
]
result = subprocess.run(cmd, capture_output=True, text=True)
if result.returncode != 0:
    print("FFmpeg error:", result.stderr[-500:])
else:
    dur = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(OUTPUT_VIDEO)],
        capture_output=True, text=True
    ).stdout.strip()
    print(f"End card video created: {OUTPUT_VIDEO} ({dur}s)")
