#!/usr/bin/env python3
"""
Grade all source clips at native resolution — no scaling.
Output goes to assets/video/graded/ keeping original dimensions.
Portrait clip (IMG_1056) gets blur-background landscape treatment first.
"""
import subprocess
from pathlib import Path

SRC = Path("/home/user/OpenMontage/projects/keeply-ad-video/assets/video")
OUT = Path("/home/user/OpenMontage/projects/keeply-ad-video/assets/video/graded")
OUT.mkdir(exist_ok=True)

# Clean cinematic grade — applied identically to all clips:
# - Subtle S-curve: lift blacks (0→0.02), gentle mid-contrast
# - Red: minimal push (0.525 midpoint) — no warm cast
# - Green: neutral
# - Blue: soft ceiling 0.97 — preserves sky/cool tones
# - Saturation 0.93: slight cinematic desaturation
# - Contrast 1.05: clean punch
GRADE = (
    "curves=r='0/0.02 0.25/0.27 0.5/0.525 0.75/0.77 1/1':"
    "g='0/0.02 0.25/0.26 0.5/0.500 0.75/0.75 1/0.99':"
    "b='0/0.02 0.25/0.26 0.5/0.500 0.75/0.75 1/0.97',"
    "eq=contrast=1.05:saturation=0.93"
)

# Clips that are natively 4K landscape — just grade, no scaling
CLIPS_4K = [
    "IMG_0972.MOV", "IMG_0974.MOV", "IMG_0975.MOV",
    "IMG_0988.MOV", "IMG_0993.MOV", "IMG_0994.MOV",
    "IMG_1005.MOV", "IMG_1009.MOV", "IMG_1028.MOV",
    "IMG_1059.MOV", "IMG_5181.MOV", "IMG_5184.MOV",
]

# 1080p clips — grade at native 1080p (will be upscaled in assembly)
CLIPS_1080 = [
    "IMG_0987.MOV",
    "IMG_5180.MOV",
]

def run(cmd, label):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  ERROR {label}: {r.stderr[-400:]}")
        return False
    return True

# ── 4K clips: apply grade only ──
for clip in CLIPS_4K:
    src = SRC / clip
    if not src.exists():
        print(f"SKIP (missing): {clip}")
        continue
    dst = OUT / (Path(clip).stem + ".mp4")
    print(f"Grading 4K: {clip}")
    cmd = [
        "ffmpeg", "-y", "-i", str(src),
        "-vf", GRADE,
        "-c:v", "libx264", "-preset", "fast", "-crf", "15",
        "-pix_fmt", "yuv420p", "-r", "30", "-an",
        str(dst)
    ]
    if run(cmd, clip):
        print(f"  -> {dst.stat().st_size//1024//1024}MB")

# ── 1080p clips: grade at native 1080p ──
for clip in CLIPS_1080:
    src = SRC / clip
    if not src.exists():
        print(f"SKIP (missing): {clip}")
        continue
    dst = OUT / (Path(clip).stem + ".mp4")
    print(f"Grading 1080p: {clip}")
    cmd = [
        "ffmpeg", "-y", "-i", str(src),
        "-vf", GRADE,
        "-c:v", "libx264", "-preset", "fast", "-crf", "15",
        "-pix_fmt", "yuv420p", "-r", "30", "-an",
        str(dst)
    ]
    if run(cmd, clip):
        print(f"  -> {dst.stat().st_size//1024//1024}MB")

# ── Portrait clip: blur-background landscape -> 4K ──
print("Converting portrait IMG_1056 to 4K landscape with blur background...")
src = SRC / "IMG_1056.MOV"
dst = OUT / "IMG_1056.mp4"
# Scale portrait to 4K height, blur for bg, overlay centered portrait on top
vf = (
    f"[0:v]scale=3840:2160:force_original_aspect_ratio=increase,crop=3840:2160,"
    f"gblur=sigma=40[bg];"
    f"[0:v]scale=-1:2160[fg];"
    f"[bg][fg]overlay=(W-w)/2:(H-h)/2,"
    + GRADE
)
cmd = [
    "ffmpeg", "-y", "-i", str(src),
    "-filter_complex", vf,
    "-c:v", "libx264", "-preset", "fast", "-crf", "15",
    "-pix_fmt", "yuv420p", "-r", "30", "-an",
    str(dst)
]
if run(cmd, "IMG_1056"):
    print(f"  -> {dst.stat().st_size//1024//1024}MB")

print("\nAll clips graded.")
