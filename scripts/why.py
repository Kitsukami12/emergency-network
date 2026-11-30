"""Explain why a clip raised an incident, using cached detections.
Usage: PYTHONPATH=backend python scripts/why.py data/clips/normal h00003.mp4"""
import pickle, sys
from pathlib import Path

import cv2

from app.services.detection import TemporalRule
from app.services.tracker import CollisionAnalyzer, estimate_severity

folder, name = Path(sys.argv[1]), sys.argv[2]
stem = Path(name).stem
dets = pickle.load(open(f"results/dets/{folder.name}_{stem}.pkl", "rb"))
an, rule = CollisionAnalyzer(), TemporalRule(cooldown_s=1e9)
cue_times = []
for t, d in dets:
    s, info = an.update(d, t)
    if s >= 0.9:
        cue_times.append(round(t, 1))
    if rule.update(s, t) is not None:
        print(f"{name}: RAISED at {t:.1f}s")
        print("  collision cue times (s):", cue_times[:40])
        print("  info:", info)
        print("  severity:", estimate_severity(info))
        cap = cv2.VideoCapture(str(folder / name))
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, frame = cap.read()
        if ok:
            for cls, x1, y1, x2, y2, conf in d:
                cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)
                cv2.putText(frame, cls, (int(x1), int(y1) - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            Path("review3").mkdir(exist_ok=True)
            out = f"review3/{stem}_{t:.1f}s.png"
            cv2.imwrite(out, frame)
            print("  saved", out)
        break
else:
    print(f"{name}: no incident. cue times (s): {cue_times[:40]}")
