"""Cache YOLO detections once, then sweep tracker settings offline.
Usage: PYTHONPATH=backend python scripts/sweep.py data/clips/accident data/clips/normal"""
import itertools, pickle, sys
from pathlib import Path

import cv2

from app.services.detection import TemporalRule, YoloDetector
from app.services.tracker import CollisionAnalyzer, estimate_severity

EXT = {".mp4", ".avi", ".mov", ".mkv"}
SAMPLE_FPS = 5
CACHE = Path("results/dets")
CACHE.mkdir(parents=True, exist_ok=True)
_det = None


def detections(path):
    global _det
    cp = CACHE / f"{path.parent.name}_{path.stem}.pkl"
    if cp.exists():
        return pickle.load(cp.open("rb"))
    _det = _det or YoloDetector()
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    step, i, out = max(1, round(fps / SAMPLE_FPS)), 0, []
    names = _det.model.names
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % step == 0:
            r = _det.model(frame, imgsz=_det.imgsz, conf=_det.conf, classes=_det.CLASSES,
                           agnostic_nms=True, device=_det.device, verbose=False)[0]
            dets = [(names[int(c)], *map(float, b), float(p))
                    for c, b, p in zip(r.boxes.cls, r.boxes.xyxy, r.boxes.conf)]
            out.append((i / fps, dets))
        i += 1
    pickle.dump(out, cp.open("wb"))
    print("cached", path.name, flush=True)
    return out


def replay(dets, cfg):
    an, rule = CollisionAnalyzer(cfg), TemporalRule(cooldown_s=1e9)
    for t, d in dets:
        s, info = an.update(d, t)
        if rule.update(s, t) is not None:
            return t, estimate_severity(info)[0]
    return None


def load(folder):
    files = sorted(f for f in Path(folder).glob("*") if f.suffix.lower() in EXT)
    return [(f.name, detections(f)) for f in files]


acc, norm = load(sys.argv[1]), load(sys.argv[2])
grid = dict(moving=[0.6, 1.0, 1.5], decel_ratio=[0.5, 0.3], min_age=[3, 6],
            fresh_s=[2.0, 4.0, float("inf")], hold_score=[0.85, 0.5])
rows = []
for vals in itertools.product(*grid.values()):
    cfg = dict(zip(grid, vals))
    hit = [n for n, d in acc if replay(d, cfg)]
    fa = [n for n, d in norm if replay(d, cfg)]
    rows.append((len(acc) - len(hit), len(fa), cfg, fa))
rows.sort(key=lambda r: (r[0], r[1]))
print(f"\n{len(acc)} accident clips, {len(norm)} normal clips. Top 12 settings:")
for missed, nfa, cfg, fa in rows[:12]:
    print(f"missed {missed}/{len(acc)}  false alarms {nfa}/{len(norm)}  {cfg}")
    print(f"      still alarming: {fa}")
