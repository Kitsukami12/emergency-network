"""Run the collision detector on every demo pool clip and save what it measured.
Usage (project root): PYTHONPATH=backend python scripts/analyze_pool.py
Writes results/clips/pool_info.json, which the simulate button reads."""
import json
from pathlib import Path

from app.services.clipinfo import analyze_clip

CLIPS = Path("results/clips")
info = {}
files = sorted(CLIPS.glob("demo_pool_*.mp4"))
for n, f in enumerate(files, 1):
    r = analyze_clip(f)                 # a fresh detector per clip, so tracks do not carry over
    info[f.stem] = r
    print(f"{n:>2}/{len(files)} {f.stem}: "
          f"{'COLLISION' if r['raised'] else 'no collision':<13} "
          f"score {r['confidence']:.2f}  {r['severity']:<8} "
          f"vehicles {r['vehicle_count']}  people {r['people_count']}")
(CLIPS / "pool_info.json").write_text(json.dumps(info, indent=1))
hits = sum(v["raised"] for v in info.values())
print(f"\n{hits}/{len(info)} clips have a confirmed collision. Saved results/clips/pool_info.json")
