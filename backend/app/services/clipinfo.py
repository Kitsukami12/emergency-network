import cv2
import numpy as np
from app.services.detection import TemporalRule, YoloDetector
from app.services.tracker import estimate_severity

class FakeDet:
    """Scores high from 2 s on, and reports 3 involved vehicles."""
    def __init__(self, high=True):
        self.info, self.high = {}, high
    def score(self, frame, t):
        if self.high and t >= 2:
            self.info = {"involved": ["car", "motorcycle", "truck"], "people_near": 2, "peak_motion": 2.0}
            return 0.9
        self.info = {}
        return 0.05


def make_clip(path, seconds=6, fps=25):
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (160, 120))
    for _ in range(seconds * fps):
        w.write(np.zeros((120, 160, 3), dtype=np.uint8))
    w.release()


def test_raised_clip_reports_counts_and_severity(tmp_path):
    p = tmp_path / "a.mp4"; make_clip(p)
    r = analyze_clip(p, detector=FakeDet(True))
    assert r["raised"] and r["confidence"] == 0.9
    assert r["vehicle_count"] == 3 and r["people_count"] == 2
    assert r["severity"] == "CRITICAL" and r["reasons"]


def test_quiet_clip_is_not_raised(tmp_path):
    p = tmp_path / "b.mp4"; make_clip(p)
    r = analyze_clip(p, detector=FakeDet(False))
    assert not r["raised"] and r["severity"] == "LOW" and r["vehicle_count"] == 0
