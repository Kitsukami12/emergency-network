"""Cut the demo pool from single-accident clips (one pool item per clip).
Usage: python scripts/make_demo_pool.py [--count 24] [--src data/clips/keep]
Needs ffmpeg. Deletes the old demo_pool_* files first."""
import argparse
import subprocess
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--src", default="data/clips/keep")
p.add_argument("--count", type=int, default=24)
args = p.parse_args()

SRC, FRAMES, CLIPS = Path(args.src), Path("results/frames"), Path("results/clips")
FRAMES.mkdir(parents=True, exist_ok=True)
CLIPS.mkdir(parents=True, exist_ok=True)
for old in list(CLIPS.glob("demo_pool_*.mp4")) + list(FRAMES.glob("demo_pool_*.jpg")):
    old.unlink()


def duration(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(f)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


files = sorted(SRC.glob("*.mp4"))
if not files:
    raise SystemExit(f"no .mp4 files in {SRC}")
# spread the picks across the whole folder so neighbouring cuts of one accident are not all chosen
step = max(len(files) / args.count, 1)
picked = [files[int(i * step)] for i in range(min(args.count, len(files)))]

for n, src in enumerate(picked, 1):
    d = duration(src)
    name = f"demo_pool_{n:02d}"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-t", "12",
                    "-vf", "scale=-2:480", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
                    "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart",
                    str(CLIPS / f"{name}.mp4")], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{min(d * 0.5, 6):.1f}", "-i", str(src),
                    "-frames:v", "1", str(FRAMES / f"{name}.jpg")], check=True)
    print(f"{name} <- {src.name} ({d:.0f}s)")
print(len(picked), "pairs written")