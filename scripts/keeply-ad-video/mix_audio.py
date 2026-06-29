#!/usr/bin/env python3
"""Mix audio: music track + 4 VO tracks with ducking, produce final 16:9 video."""
import subprocess, sys

PROJECT = "/home/user/OpenMontage/projects/keeply-ad-video"

VIDEO_ONLY   = f"{PROJECT}/renders/video_only.mp4"
MUSIC        = f"{PROJECT}/assets/music/full_throttle.wav"
VO1          = f"{PROJECT}/assets/audio/vo_1.mp3"
VO2          = f"{PROJECT}/assets/audio/vo_2.mp3"
VO3          = f"{PROJECT}/assets/audio/vo_3.mp3"
VO4          = f"{PROJECT}/assets/audio/vo_4.mp3"
OUTPUT_16_9  = f"{PROJECT}/renders/keeply_ad_16x9.mp4"

VIDEO_DUR = 80.333  # seconds

# VO placement (seconds into timeline)
VO1_START = 8.0
VO2_START = 30.31
VO3_START = 40.61
VO4_START = 67.0

# VO durations
VO1_DUR = 2.742857
VO2_DUR = 2.220408
VO3_DUR = 4.179592
VO4_DUR = 2.037551

def ms(s): return int(s * 1000)

# Build adelay filter strings (adelay needs milliseconds, both channels)
def adelay_str(start_s):
    d = ms(start_s)
    return f"adelay={d}|{d}"

# Music ducking: reduce to 18% (-15dB) during VO windows (+0.3s padding each side)
# Use volume filter with 'enable' time expressions
duck_pads = 0.3
def duck_expr(starts, durs):
    conditions = []
    for s, d in zip(starts, durs):
        t0 = s - duck_pads
        t1 = s + d + duck_pads
        conditions.append(f"(between(t,{t0:.3f},{t1:.3f}))")
    # When any condition is true, duck to 0.18 volume
    all_conds = "+".join(conditions)
    return f"volume=enable='{all_conds}':volume=0.18:eval=frame,volume=enable='not({all_conds})':volume=1.0:eval=frame"

vo_starts = [VO1_START, VO2_START, VO3_START, VO4_START]
vo_durs   = [VO1_DUR, VO2_DUR, VO3_DUR, VO4_DUR]

# Build the filter_complex
# Inputs: 0=video, 1=music, 2=vo1, 3=vo2, 4=vo3, 5=vo4
filter_complex = (
    # Music: trim to video duration, fade out last 2s, duck under VO
    f"[1:a]atrim=0:{VIDEO_DUR},afade=t=in:ss=0:d=1.5,afade=t=out:st={VIDEO_DUR-2}:d=2,"
    f"volume=1.0[music_full];"
    # Duck music around VO windows
    f"[music_full]asplit=1[music_split];"
    # For simplicity: use a single volume expression for ducking
    + ",".join([
        f"[music_split]"
        f"volume='if(between(t,{VO1_START-duck_pads:.2f},{VO1_START+VO1_DUR+duck_pads:.2f})+between(t,{VO2_START-duck_pads:.2f},{VO2_START+VO2_DUR+duck_pads:.2f})+between(t,{VO3_START-duck_pads:.2f},{VO3_START+VO3_DUR+duck_pads:.2f})+between(t,{VO4_START-duck_pads:.2f},{VO4_START+VO4_DUR+duck_pads:.2f}),0.15,1.0)':eval=frame[music]"
    ]) + ";"
    # VO1
    f"[2:a]{adelay_str(VO1_START)}[vo1];"
    # VO2
    f"[3:a]{adelay_str(VO2_START)}[vo2];"
    # VO3
    f"[4:a]{adelay_str(VO3_START)}[vo3];"
    # VO4
    f"[5:a]{adelay_str(VO4_START)}[vo4];"
    # Mix all audio together
    f"[music][vo1][vo2][vo3][vo4]amix=inputs=5:duration=first:dropout_transition=0.5,alimiter=level_in=1:level_out=0.98:limit=0.98[audio_out]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", VIDEO_ONLY,      # 0: video
    "-i", MUSIC,           # 1: music
    "-i", VO1,             # 2: vo1
    "-i", VO2,             # 3: vo2
    "-i", VO3,             # 4: vo3
    "-i", VO4,             # 5: vo4
    "-filter_complex", filter_complex,
    "-map", "0:v",
    "-map", "[audio_out]",
    "-c:v", "copy",
    "-c:a", "aac", "-b:a", "192k",
    "-shortest",
    OUTPUT_16_9
]

print("Mixing audio and producing 16:9 master...")
print(f"  Music: {MUSIC}")
print(f"  VO1 @ {VO1_START}s, VO2 @ {VO2_START}s, VO3 @ {VO3_START}s, VO4 @ {VO4_START}s")

result = subprocess.run(cmd, capture_output=True, text=True)
if result.returncode != 0:
    print("ERROR:", result.stderr[-2000:])
    sys.exit(1)

# Verify
dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration",
           "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_16_9]
dur = subprocess.run(dur_cmd, capture_output=True, text=True).stdout.strip()
print(f"\n16:9 master created: {OUTPUT_16_9}")
print(f"Duration: {dur}s")
print(f"File size: {__import__('os').path.getsize(OUTPUT_16_9) / 1024 / 1024:.1f} MB")
