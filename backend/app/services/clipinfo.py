"""Run the collision detector on one clip and summarise what it measured.
Used by scripts/analyze_pool.py and scripts/seed_demo.py."""
import cv2

from app.services.detection import TemporalRule, YoloDetector
from app.services.tracker import estimate_severity

SAMPLE_FPS = 5


def analyze_clip(path, detector=None, sample_fps=SAMPLE_FPS):
    """Returns {raised, confidence, severity, reasons, vehicle_count, people_count}.
    raised = the temporal rule fired (a collision was confirmed). When it did not fire,
    the numbers come from the frame with the highest score, and raised is False."""
    det = detector or YoloDetector()
    rule = TemporalRule(cooldown_s=1e9)
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    step = max(1, round(fps / sample_fps))
    i, best, best_info, raised, raised_info = 0, 0.0, {}, False, {}
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % step == 0:
            t = i / fps
            s = det.score(frame, t)
            if s > best:
                best, best_info = s, dict(det.info)
            if not raised and rule.update(s, t) is not None:
                raised, raised_info = True, dict(det.info)
        i += 1
    cap.release()
    info = raised_info if raised else best_info
    label, why = estimate_severity(info)
    return {
        "raised": raised,
        "confidence": round(best, 2),
        "severity": label,
        "reasons": why,
        "vehicle_count": len(info.get("involved") or []),
        "people_count": int(info.get("people_near", 0)),
    }
