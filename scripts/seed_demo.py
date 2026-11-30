"""Seed one demo incident per site in demo_sites.json.
Each site gets a pool clip where the detector confirmed a collision, with the severity,
confidence and counts the detector measured on that exact clip.
Run first:  python scripts/make_demo_pool.py --count 40
            PYTHONPATH=backend python scripts/analyze_pool.py
Then (server running, after pressing Reset in the dashboard):
            python scripts/seed_demo.py [--only demo-rajwada]"""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(".env")
ap = argparse.ArgumentParser()
ap.add_argument("--only")
args = ap.parse_args()

API = os.getenv("API_URL", "http://127.0.0.1:8000")
HEADERS = {"X-API-Key": os.getenv("AGENT_API_KEY", "")}
CLIPS, FRAMES = Path("results/clips"), Path("results/frames")

info_file = CLIPS / "pool_info.json"
if not info_file.exists():
    raise SystemExit("results/clips/pool_info.json not found. Run scripts/analyze_pool.py first.")
info = json.loads(info_file.read_text())
raised = [s for s, m in info.items() if m["raised"] and (CLIPS / f"{s}.mp4").exists()]
RANK = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
by_sev = {r: sorted(k for k in raised if info[k]["severity"] == r) for r in RANK}
good = []
while any(by_sev.values()):          # take one clip per severity in turn
    for r in RANK:
        if by_sev[r]:
            good.append(by_sev[r].pop(0))
if not good:
    raise SystemExit("No pool clip has a confirmed collision. Build a bigger pool: "
                     "python scripts/make_demo_pool.py --count 60, then analyze_pool.py again.")
print(f"{len(good)} of {len(info)} pool clips have a confirmed collision")

sites = json.load(open("demo_sites.json"))
for i, site in enumerate(sites):
    if args.only and site["id"] != args.only:
        continue
    stem = good[i % len(good)]
    meta = info[stem]
    body = {
        "location": {"lat": site["lat"], "lon": site["lon"]},
        "severity": meta["severity"],
        "source": "camera", "camera_id": site["id"],
        "detection_confidence": meta["confidence"],
        "frame_path": str(FRAMES / f"{stem}.jpg"),     # the dashboard finds the clip from this name
        "vehicle_count": meta["vehicle_count"],
        "people_count": meta["people_count"],
        "detected_at": datetime.now(timezone.utc).isoformat(),
        "description": f"Recorded clip at {site['name']}. " + "; ".join(meta["reasons"] or ["collision confirmed"]),
    }
    r = requests.post(f"{API}/accidents", json=body, headers=HEADERS, timeout=15)
    print(f"{site['id']}: {r.status_code} {r.json().get('accident_id', r.text[:80])} "
          f"({stem}, {meta['severity']}, vehicles {meta['vehicle_count']}, people {meta['people_count']})")
