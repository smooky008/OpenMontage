#!/usr/bin/env python3
"""
Step 4: Composite opening text PNG + VO subtitle PNGs onto assembled_raw.mp4.
All overlays are transparent RGBA PNGs, applied with alpha fade via FFmpeg.

Run render_opening_text.py and render_vo_overlays.py first.
"""
import subprocess, sys
from pathlib import Path

PROJECT   = Path("/home/user/OpenMontage/projects/keeply-ad-video")
ASSEMBLED = PROJECT / "renders/assembled_raw.mp4"
OUTPUT    = PROJECT / "renders/video_only.mp4"
VO_DIR    = PROJECT / "assets/video/vo_overlays"

OPENING_PNG = PROJECT / "assets/video/opening_text_overlay.png"
VO_PNGS     = [VO_DIR / f"vo_{i}.png" for i in range(1, 5)]

# Opening text: visible 0.5s → 7.5s (fades in 0.5s, out 0.5s)
OPEN_START  = 0.5
OPEN_DUR    = 7.0    # visible duration before fade-out begins
OPEN_FADE   = 0.5    # fade in and out duration

# VO subtitle timing  (start_sec, visible_duration_sec)
VO_TIMES = [
    (11.5, 2.74),
    (26.0, 2.22),
    (36.5, 4.18),
    (52.0, 2.04),
]
VO_FADE = 0.25

def probe_dur(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True)
    return float(r.stdout.strip())

for p in [ASSEMBLED, OPENING_PNG] + VO_PNGS:
    if not p.exists():
        print(f"MISSING: {p}")
        sys.exit(1)

video_dur = probe_dur(ASSEMBLED)
print(f"Assembled video : {video_dur:.2f}s")

# ── Inputs ────────────────────────────────────────────────────────────────────
# [0]   assembled video
# [1]   opening_text_overlay.png (RGBA, looped for full video duration)
# [2-5] vo_1.png … vo_4.png     (RGBA, looped for full video duration)
#
# All PNGs are looped for the entire video at 30fps.
# The fade filter modifies the alpha channel only (alpha=1 flag) using absolute
# timestamps so each PNG is visible only during its window.

ALL_PNGS = [OPENING_PNG] + VO_PNGS
inputs = ["-i", str(ASSEMBLED)]
for png in ALL_PNGS:
    inputs += ["-loop", "1", "-framerate", "30", "-t", f"{video_dur:.3f}", "-i", str(png)]

# ── filter_complex ────────────────────────────────────────────────────────────
# Opening text fades in at OPEN_START, fades out after OPEN_START+OPEN_DUR
open_fade_out = OPEN_START + OPEN_DUR

fc = f"[0:v]setpts=PTS-STARTPTS[base]"

# Opening text PNG is input [1]
fc += (
    f";[1:v]"
    f"fade=in:st={OPEN_START:.3f}:d={OPEN_FADE}:alpha=1,"
    f"fade=out:st={open_fade_out:.3f}:d={OPEN_FADE}:alpha=1"
    f"[sub0]"
    f";[base][sub0]overlay=0:0[ov0]"
)

prev = "[ov0]"
for i, (start, dur) in enumerate(VO_TIMES):
    vi       = 2 + i           # input index (opening=1, vo1=2, vo2=3, ...)
    fo_start = start + dur - VO_FADE
    is_last  = (i == len(VO_TIMES) - 1)
    out_lbl  = "[vfinal]" if is_last else f"[ov{i+1}]"

    fc += (
        f";[{vi}:v]"
        f"fade=in:st={start:.3f}:d={VO_FADE}:alpha=1,"
        f"fade=out:st={fo_start:.3f}:d={VO_FADE}:alpha=1"
        f"[sub{i+1}]"
        f";{prev}[sub{i+1}]overlay=0:0{out_lbl}"
    )
    prev = out_lbl

# ── Run ───────────────────────────────────────────────────────────────────────
cmd = (
    ["ffmpeg", "-y"]
    + inputs
    + [
        "-filter_complex", fc,
        "-map", "[vfinal]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16",
        "-pix_fmt", "yuv420p",
        str(OUTPUT),
    ]
)

print("\nApplying overlays...")
r = subprocess.run(cmd, capture_output=True, text=True)
if r.returncode != 0:
    print("ERROR:", r.stderr[-4000:])
    sys.exit(1)

dur  = probe_dur(OUTPUT)
size = OUTPUT.stat().st_size / 1024 / 1024
print(f"\n✓ video_only.mp4: {dur:.2f}s | {size:.0f}MB")
print(f"  {OUTPUT}")
