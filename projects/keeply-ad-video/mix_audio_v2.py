#!/usr/bin/env python3
"""
Mix audio: music + 4 VO tracks with smooth ducking.
Fixes: longer fade ramps (no pop), correct VO timings for new edit.
"""
import subprocess, sys, os
from pathlib import Path

PROJECT = Path("/home/user/OpenMontage/projects/keeply-ad-video")

VIDEO_ONLY  = PROJECT / "renders/video_only.mp4"
MUSIC       = PROJECT / "assets/music/full_throttle.wav"
VO1         = PROJECT / "assets/audio/vo_1.mp3"
VO2         = PROJECT / "assets/audio/vo_2.mp3"
VO3         = PROJECT / "assets/audio/vo_3.mp3"
VO4         = PROJECT / "assets/audio/vo_4.mp3"
OUTPUT_16_9 = PROJECT / "renders/keeply_ad_16x9.mp4"
OUTPUT_1X1  = PROJECT / "renders/keeply_ad_1x1.mp4"

def probe_dur(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True
    )
    return float(r.stdout.strip())

VIDEO_DUR = probe_dur(VIDEO_ONLY)
print(f"Video duration: {VIDEO_DUR:.3f}s")

# VO placement — matched to the new edit structure
VO1_START = 11.5   # "Your home, your property, your standards"
VO2_START = 26.0   # "At Keeply, we bring the whole team"
VO3_START = 36.5   # "from kitchens to gardens, inside and out"
VO4_START = 52.0   # "Keeply, care made simple"

VO1_DUR = 2.742857
VO2_DUR = 2.220408
VO3_DUR = 4.179592
VO4_DUR = 2.037551

def ms(s): return int(s * 1000)

# Ducking: longer 0.6s padding + smooth ramp transition via volume expression
DUCK_PAD = 0.6     # seconds before/after VO where music ducks
DUCK_RAMP = 0.5    # seconds for the volume to ramp down/up (smooth, no pop)
DUCK_LEVEL = 0.12  # music volume during VO (very quiet)

def duck_window(s, d):
    """Return (t_start_fade_in, t_duck_start, t_duck_end, t_end_fade_out)"""
    return (s - DUCK_PAD - DUCK_RAMP, s - DUCK_PAD, s + d + DUCK_PAD, s + d + DUCK_PAD + DUCK_RAMP)

windows = [duck_window(s, d) for s, d in [
    (VO1_START, VO1_DUR),
    (VO2_START, VO2_DUR),
    (VO3_START, VO3_DUR),
    (VO4_START, VO4_DUR),
]]

# Build smooth volume expression using linear ramps
def vol_expr(windows):
    """Generate volume expression — ramps smoothly between 1.0 and DUCK_LEVEL."""
    parts = []
    for (t0, t1, t2, t3) in windows:
        # Ramp down: t0→t1, flat duck: t1→t2, ramp up: t2→t3
        parts.append(
            f"if(between(t,{t0:.3f},{t1:.3f}),"
            f"1.0-({1.0-DUCK_LEVEL})*(t-{t0:.3f})/{DUCK_RAMP:.3f},"
            f"if(between(t,{t1:.3f},{t2:.3f}),"
            f"{DUCK_LEVEL},"
            f"if(between(t,{t2:.3f},{t3:.3f}),"
            f"{DUCK_LEVEL}+({1.0-DUCK_LEVEL})*(t-{t2:.3f})/{DUCK_RAMP:.3f},"
            f"999999)))"  # sentinel — fall through to next window or default
        )
    # Chain: if in any duck window → that value; else 1.0
    # Build nested if chain
    expr = "1.0"
    for part in reversed(parts):
        expr = part.replace("999999", expr)
    return f"volume='min(1.0,{expr})':eval=frame"

music_duck = vol_expr(windows)

def adelay(s):
    d = ms(s)
    return f"adelay={d}|{d}"

filter_complex = (
    # Music: trim to video length, fade in 1.5s, fade out last 3s
    f"[1:a]atrim=0:{VIDEO_DUR:.3f},"
    f"afade=t=in:ss=0:d=1.5,"
    f"afade=t=out:st={VIDEO_DUR-3.0:.3f}:d=3.0,"
    f"volume=0.85,"          # overall music level
    f"{music_duck}[music];"

    # VO tracks: delay to their start positions, boost slightly
    f"[2:a]{adelay(VO1_START)},volume=1.4[vo1];"
    f"[3:a]{adelay(VO2_START)},volume=1.4[vo2];"
    f"[4:a]{adelay(VO3_START)},volume=1.4[vo3];"
    f"[5:a]{adelay(VO4_START)},volume=1.4[vo4];"

    # Mix all together, normalize output
    f"[music][vo1][vo2][vo3][vo4]"
    f"amix=inputs=5:duration=first:dropout_transition=2.0,"
    f"alimiter=level_in=1:level_out=0.95:limit=0.95:attack=5:release=50"
    f"[audio_out]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", str(VIDEO_ONLY),
    "-i", str(MUSIC),
    "-i", str(VO1),
    "-i", str(VO2),
    "-i", str(VO3),
    "-i", str(VO4),
    "-filter_complex", filter_complex,
    "-map", "0:v",
    "-map", "[audio_out]",
    "-c:v", "copy",
    "-c:a", "aac", "-b:a", "256k",
    "-shortest",
    str(OUTPUT_16_9)
]

print("Mixing audio...")
print(f"  VO1 @ {VO1_START}s | VO2 @ {VO2_START}s | VO3 @ {VO3_START}s | VO4 @ {VO4_START}s")

r = subprocess.run(cmd, capture_output=True, text=True)
if r.returncode != 0:
    print("ERROR:", r.stderr[-2000:])
    sys.exit(1)

dur = probe_dur(OUTPUT_16_9)
size = OUTPUT_16_9.stat().st_size / 1024 / 1024
print(f"\n✓ 16:9 master: {OUTPUT_16_9}")
print(f"  Duration: {dur:.2f}s | Size: {size:.0f}MB")

# ─────────────────────────────────
# 1:1 square crop (center crop)
# ─────────────────────────────────
print("\nCreating 1:1 square version...")
# For 3840x2160 → crop to 2160x2160 (center crop)
cmd2 = [
    "ffmpeg", "-y",
    "-i", str(OUTPUT_16_9),
    "-vf", "crop=2160:2160:(iw-2160)/2:0",
    "-c:v", "libx264", "-preset", "fast", "-crf", "17",
    "-c:a", "copy",
    "-pix_fmt", "yuv420p",
    str(OUTPUT_1X1)
]
r2 = subprocess.run(cmd2, capture_output=True, text=True)
if r2.returncode != 0:
    print("1:1 ERROR:", r2.stderr[-500:])
else:
    size2 = OUTPUT_1X1.stat().st_size / 1024 / 1024
    print(f"✓ 1:1 square: {OUTPUT_1X1} ({size2:.0f}MB)")
