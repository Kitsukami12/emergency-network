"""Seed one demo incident per site in demo_sites.json, each with a browser-playable clip.
The detector runs on each clip, so severity, confidence and counts are measured, not typed in.
Usage (server running): PYTHONPATH=backend python scripts/seed_demo.py [--only demo-rajwada]
Needs ffmpeg and the single-accident clips in data/clips/keep."""
import argparse
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

from app.services.clipinfo import analyze_clip

load_dotenv(".env")
ap = argparse.ArgumentParser()
ap.add_argument("--only")
args = ap.parse_args()

API = os.getenv("API_URL", "http://127.0.0.1:8000")
HEADERS = {"X-API-Key": os.getenv("AGENT_API_KEY", "")}
SRC = Path("data/clips/keep")
FRAMES, CLIPS = Path("results/frames"), Path("results/clips")
FRAMES.mkdir(parents=True, exist_ok=True)
CLIPS.mkdir(parents=True, exist_ok=True)


def duration(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(p)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


sites = json.load(open("demo_sites.json"))
pool = sorted(SRC.glob("*.mp4"))
step = max(len(pool) // max(len(sites), 1), 1)

for i, site in enumerate(sites):
    if args.only and site["id"] != args.only:
        continue
    src = pool[(i * step + 3) % len(pool)]
    stem = f"{site['id']}_{datetime.now():%Y%m%d_%H%M%S}"
    clip, frame = CLIPS / f"{stem}.mp4", FRAMES / f"{stem}.jpg"
    # H.264, no audio, faststart: plays in every browser, including Safari
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-t", "40",
                    "-vf", "scale=-2:480", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "28", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart",
                    str(clip)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(duration(src) / 2),
                    "-i", str(src), "-frames:v", "1", str(frame)], check=True)

    meta = analyze_clip(clip)      # run the detector on the clip the dashboard will play
    body = {
        "location": {"lat": site["lat"], "lon": site["lon"]},
        "severity": meta["severity"] if meta["raised"] else site["severity"],
        "source": "camera", "camera_id": site["id"],
        "detection_confidence": meta["confidence"],
        "frame_path": str(frame),
        "vehicle_count": meta["vehicle_count"],
        "people_count": meta["people_count"],
        "detected_at": datetime.now(timezone.utc).isoformat(),
        "description": (f"Recorded clip at {site['name']}. "
                        + ("; ".join(meta["reasons"]) if meta["raised"]
                           else "Detector found no collision; severity set by hand.")),
    }
    r = requests.post(f"{API}/accidents", json=body, headers=HEADERS, timeout=15)
    tag = "collision" if meta["raised"] else "no collision found"
    print(f"{site['id']}: {r.status_code} {r.json().get('accident_id', r.text[:80])} "
          f"({src.name}, {tag}, {meta['severity']})")