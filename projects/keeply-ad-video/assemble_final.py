#!/usr/bin/env python3
"""
Full video assembly pipeline:
1. Trim graded clips to edit points, normalize to 3840x2160
2. Assemble with 0.25s xfade dissolve transitions
3. Append brand end card (upscaled to 4K)
4. Composite opening text overlay (first ~9.5s)
5. Add VO text overlays via drawtext
6. Output: renders/video_only.mp4
"""
import subprocess, sys, json, os
from pathlib import Path

PROJECT = Path("/home/user/OpenMontage/projects/keeply-ad-video")
GRADED  = PROJECT / "assets/video/graded"
TRIMMED = PROJECT / "assets/video/trimmed_v2"
RENDERS = PROJECT / "renders"
TRIMMED.mkdir(exist_ok=True)
RENDERS.mkdir(exist_ok=True)

ENDCARD_SRC = PROJECT / "assets/video/concat_ready/16_brand_endcard.mp4"
OPENING_OVERLAY = PROJECT / "assets/video/opening_text_overlay.webm"
if not OPENING_OVERLAY.exists():
    OPENING_OVERLAY = PROJECT / "assets/video/opening_text_overlay.mov"

OUTPUT = RENDERS / "video_only.mp4"

W, H = 3840, 2160  # 4K output

# ──────────────────────────────────────────────────────────
# EDIT DECISIONS: (graded_file, in_point, out_point)
# ──────────────────────────────────────────────────────────
CUTS = [
    # Opening — "Your Home. Our Mission." text overlay on top
    ("IMG_1056.mp4",  0.0,   6.47),   # 0  |  6.47s | sunglasses (FULL clip)
    ("IMG_1059.mp4",  0.0,   3.09),   # 1  |  3.09s | gloves close-up (FULL clip)
    ("IMG_0972.mp4",  0.0,   2.52),   # 2  |  2.52s | outdoor workers looking

    # VO1 @ ~11.5s: "Your home, your property, your standards"
    ("IMG_1009.mp4",  0.0,   1.00),   # 3  |  1.00s | van quick cut
    ("IMG_0988.mp4",  0.0,   3.70),   # 4  |  3.70s | garden / palm tree crew
    ("IMG_0993.mp4",  0.0,   3.78),   # 5  |  3.78s | balcony pressure wash

    # VO2 @ ~26s: "At Keeply, we bring the whole team"
    ("IMG_5181.mp4",  0.0,   7.15),   # 6  |  7.15s | aerial workers arriving
    ("IMG_5184.mp4",  0.0,   1.87),   # 7  |  1.87s | outdoor quick cut
    ("IMG_1028.mp4",  0.0,   3.08),   # 8  |  3.08s | garden rock clearing

    # VO3 @ ~36s: "from kitchens to gardens, inside and out"
    ("IMG_0975.mp4",  0.0,   1.37),   # 9  |  1.37s | garage (gloves visible)
    ("IMG_0974.mp4",  0.0,   1.64),   # 10 |  1.64s | kitchen + backpack vac
    ("IMG_5180.mp4",  1.0,   9.0 ),   # 11 |  8.00s | living room sofa team

    # Transition / exterior variety
    ("IMG_1005.mp4",  0.0,   6.20),   # 12 |  6.20s | pressure washing walkway

    # VO4 @ ~52s: "Keeply, care made simple"
    ("IMG_0987.mp4",  0.5,   6.5 ),   # 13 |  6.00s | open-plan living/kitchen
    ("IMG_0994.mp4",  0.0,   5.97),   # 14 |  5.97s | floor polishing machine
]

XFADE_DUR   = 0.25   # dissolve between clips
MIN_FOR_XF  = 1.2    # clips shorter than this get hard cut (0.05s)

# ─────────────────────────────────
# VO text timing (seconds into final video)
# Updated for new edit structure
# ─────────────────────────────────
VO_TEXTS = [
    # (start_sec, duration_sec, line1, line2_or_None, keyword_to_color_orange)
    (11.5,  2.74, "Your home, your property,",   "your standards.",   None),
    (26.0,  2.22, "At Keeply, we bring",          "the whole team.",   "Keeply"),
    (36.5,  4.18, "Kitchens to gardens —",        "inside and out.",   None),
    (52.0,  2.04, "Keeply.",                       "Care made simple.", "Keeply."),
]

def run(cmd, label=""):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  ERROR {label}:\n{r.stderr[-500:]}")
        return False
    return True

def probe_dur(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True
    )
    return float(r.stdout.strip())

# ─────────────────────────────────────────────────────
# Step 1: Trim & normalize each clip to 4K
# ─────────────────────────────────────────────────────
print("Step 1: Trimming and normalizing clips to 4K...")
clip_files = []
clip_durs   = []

for i, (fname, t_in, t_out) in enumerate(CUTS):
    src = GRADED / fname
    if not src.exists():
        print(f"  MISSING: {src}")
        sys.exit(1)

    dur = t_out - t_in
    clip_durs.append(dur)
    out = TRIMMED / f"clip_{i:02d}.mp4"
    clip_files.append(str(out))

    # Check source native dimensions
    dims = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height",
         "-of", "csv=p=0", str(src)],
        capture_output=True, text=True
    ).stdout.strip().split(",")
    src_w, src_h = int(dims[0]), int(dims[1])

    if src_w == W and src_h == H:
        # Native 4K — just trim
        scale_vf = ""
    else:
        # Scale up to 4K with padding (1080p → 4K)
        scale_vf = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,"

    vf = f"{scale_vf}fps=30"

    print(f"  [{i:02d}] {fname} [{t_in:.2f}→{t_out:.2f}] ({dur:.2f}s) {src_w}x{src_h}")
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(t_in), "-to", str(t_out),
        "-i", str(src),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "15",
        "-pix_fmt", "yuv420p",
        "-an",
        str(out)
    ]
    if not run(cmd, f"clip_{i:02d}"):
        sys.exit(1)

# ─────────────────────────────────────────────────────
# Step 2: Prepare end card (scale to 4K)
# ─────────────────────────────────────────────────────
print("\nStep 2: Scaling end card to 4K...")
endcard_4k = TRIMMED / "endcard_4k.mp4"
cmd = [
    "ffmpeg", "-y", "-i", str(ENDCARD_SRC),
    "-vf", f"scale={W}:{H}:flags=lanczos,setsar=1,fps=30",
    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "15",
    "-pix_fmt", "yuv420p", "-an",
    str(endcard_4k)
]
if not run(cmd, "endcard_4k"):
    sys.exit(1)
endcard_dur = probe_dur(endcard_4k)
print(f"  End card: {endcard_dur:.2f}s @ 4K")

# ─────────────────────────────────────────────────────
# Step 3: Assemble with xfade transitions
# ─────────────────────────────────────────────────────
print("\nStep 3: Assembling clips with xfade...")

all_files  = clip_files + [str(endcard_4k)]
all_durs   = clip_durs  + [endcard_dur]
n = len(all_files)

inputs = []
for f in all_files:
    inputs += ["-i", f]

# Build filter chain
fc_parts = []
prev      = "[0:v]"
offset    = 0.0

for i in range(1, n):
    d    = all_durs[i-1]
    use_xf = (d >= MIN_FOR_XF and all_durs[i] >= MIN_FOR_XF)
    xf   = XFADE_DUR if use_xf else 0.05
    offset += d - xf
    label  = "[vout]" if i == n-1 else f"[xf{i}]"
    fc_parts.append(
        f"{prev}[{i}:v]xfade=transition=fade:duration={xf:.3f}:offset={offset:.4f}{label}"
    )
    prev = label

assembled = RENDERS / "assembled_raw.mp4"
cmd = (
    ["ffmpeg", "-y"] + inputs +
    ["-filter_complex", ";".join(fc_parts),
     "-map", "[vout]",
     "-c:v", "libx264", "-preset", "fast", "-crf", "16",
     "-pix_fmt", "yuv420p",
     str(assembled)]
)
if not run(cmd, "assembly"):
    sys.exit(1)

total_dur = probe_dur(assembled)
print(f"  Assembled: {total_dur:.2f}s")

# ─────────────────────────────────────────────────────
# Compute clip start times for VO overlay timing
# ─────────────────────────────────────────────────────
clip_starts = []
t = 0.0
for i, d in enumerate(all_durs):
    clip_starts.append(t)
    use_xf = (d >= MIN_FOR_XF and i < n-1 and all_durs[min(i+1,n-1)] >= MIN_FOR_XF)
    xf = XFADE_DUR if use_xf else 0.05
    t += d - xf

timings = [{"clip": i, "file": Path(f).name, "start": round(clip_starts[i], 3), "dur": round(all_durs[i], 3)}
           for i, f in enumerate(all_files)]
with open(PROJECT / "artifacts/clip_timings.json", "w") as fp:
    json.dump(timings, fp, indent=2)
print("\nClip timeline:")
for t in timings:
    print(f"  [{t['clip']:02d}] {t['file']:20s} @ {t['start']:.2f}s  ({t['dur']:.2f}s)")

# ─────────────────────────────────────────────────────
# Step 4: Composite opening text + VO drawtext
# ─────────────────────────────────────────────────────
print("\nStep 4: Adding text overlays...")

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
if not Path(FONT).exists():
    # fallback
    fonts = list(Path("/usr/share/fonts").rglob("*Bold*.ttf"))
    FONT  = str(fonts[0]) if fonts else "Arial"

def esc(s):
    return s.replace("'", "\\'").replace(":", "\\:")

def drawtext_block(text, start, duration, y_pos, fontsize, color, alpha_expr):
    return (
        f"drawtext=fontfile='{FONT}':"
        f"text='{esc(text)}':"
        f"fontcolor={color}:"
        f"fontsize={fontsize}:"
        f"x=(w-text_w)/2:y={y_pos}:"
        f"alpha='{alpha_expr}':"
        f"shadowcolor=black@0.6:shadowx=3:shadowy=3"
    )

def fade_alpha(start, duration, fade=0.3):
    t0 = start
    t1 = start + fade
    t2 = start + duration - fade
    t3 = start + duration
    return (
        f"if(lt(t,{t0}),0,"
        f"if(lt(t,{t1}),(t-{t0})/{fade},"
        f"if(lt(t,{t2}),1,"
        f"if(lt(t,{t3}),({t3}-t)/{fade},0))))"
    )

# Build VO drawtext filters
vf_filters = []

for (vo_start, vo_dur, line1, line2, _keyword) in VO_TEXTS:
    alpha = fade_alpha(vo_start, vo_dur, 0.25)
    fs    = 72  # 4K font size
    y1    = H - 280
    y2    = H - 180
    vf_filters.append(drawtext_block(line1, vo_start, vo_dur, y1, fs, "white", alpha))
    if line2:
        vf_filters.append(drawtext_block(line2, vo_start, vo_dur, y2, fs, "white", alpha))

# Opening text: if overlay file exists, composite it; otherwise use drawtext
if OPENING_OVERLAY.exists():
    print(f"  Using opening text overlay: {OPENING_OVERLAY}")
    ot_dur = probe_dur(OPENING_OVERLAY)
    fc_overlay = (
        f"[main][1:v]overlay=0:0:enable='between(t,0,{ot_dur:.2f})'[ov];"
        f"[ov]{','.join(vf_filters)}[vfinal]"
        if vf_filters else
        f"[main][1:v]overlay=0:0:enable='between(t,0,{ot_dur:.2f})'[vfinal]"
    )
    cmd = [
        "ffmpeg", "-y",
        "-i", str(assembled),
        "-i", str(OPENING_OVERLAY),
        "-filter_complex",
            f"[0:v]setpts=PTS-STARTPTS[main];"
            + fc_overlay,
        "-map", "[vfinal]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16",
        "-pix_fmt", "yuv420p",
        str(OUTPUT)
    ]
else:
    # Fallback: opening text via drawtext too
    print("  No opening overlay file — using drawtext for all text")
    OPEN_FS = 120
    open_texts = [
        drawtext_block("/ YOUR HOME.",  0.5, 8.0, H//2 - 100, OPEN_FS, "white",        fade_alpha(0.5, 7.5, 0.4)),
        drawtext_block("/ OUR MISSION.",0.8, 8.0, H//2 + 60,  OPEN_FS, "#f88f2a",      fade_alpha(0.8, 7.2, 0.4)),
    ]
    all_filters = open_texts + vf_filters
    vf_str = ",".join(all_filters)
    cmd = [
        "ffmpeg", "-y", "-i", str(assembled),
        "-vf", vf_str,
        "-c:v", "libx264", "-preset", "fast", "-crf", "16",
        "-pix_fmt", "yuv420p",
        str(OUTPUT)
    ]

if not run(cmd, "overlays"):
    sys.exit(1)

final_dur  = probe_dur(OUTPUT)
final_size = OUTPUT.stat().st_size / 1024 / 1024
print(f"\n✓ video_only.mp4: {final_dur:.2f}s | {final_size:.0f}MB")
print(f"  Path: {OUTPUT}")
