from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core import auth, scope
from app.routers import scoped
from app.core.enums import AccidentStatus as S


def _acc(i, status, amb, frame):
    return SimpleNamespace(accident_id=i, status=status, assigned_ambulance_id=amb,
                           frame_path=f"results/frames/{frame}.jpg")


class FakeDB:
    def __init__(self):
        self.notes = [
            {"notification_id": "NTF-1", "accident_id": "ACC-1", "hospital_id": "H1"},
            {"notification_id": "NTF-2", "accident_id": "ACC-2", "hospital_id": "H2"},
            {"notification_id": "NTF-3", "accident_id": "ACC-3", "hospital_id": "H1"},
        ]
        self.accs = [_acc("ACC-1", S.AMBULANCE_ASSIGNED, "A1", "s1"),
                     _acc("ACC-2", S.EN_ROUTE, "A2", "s2"),
                     _acc("ACC-3", S.RESOLVED, "A3", "s3")]
        self.ambs = [SimpleNamespace(ambulance_id=i) for i in ("A1", "A2", "A3", "A4")]

    def list_notifications(self, hospital_id=None):
        return [n for n in self.notes if hospital_id in (None, n["hospital_id"])]

    def list_accidents(self):
        return self.accs

    def list_ambulances(self):
        return self.ambs


class DB(FakeDB):
    def list_hospitals(self):
        return [{"hospital_id": "H1", "name": "Medanta", "lat": 1.0, "lon": 2.0},
                {"hospital_id": "H2", "name": "Bafna", "lat": 3.0, "lon": 4.0}]


@pytest.fixture(autouse=True)
def world(monkeypatch, tmp_path):
    monkeypatch.setattr(scope, "get_db", lambda: DB())
    monkeypatch.setattr(auth, "USERS_FILE", tmp_path / "users.json")
    auth._cache.clear()


def req(role="hospital", hid="H1"):
    user = {
        "name": "u",
        "role": role,
        "hospital_id": hid,
        "hospital": "x",
        "ambulance_id": "A1" if hid == "H1" else "A2",
    } if role else None
    return SimpleNamespace(state=SimpleNamespace(user=user))


def status_of(fn, *a):
    try:
        fn(*a)
    except HTTPException as e:
        return e.status_code
    return 200


def test_scoped_lists_contain_only_this_hospitals_data():
    assert [a.accident_id for a in scoped.accidents(req())] == ["ACC-1"]
    assert [m.ambulance_id for m in scoped.ambulances(req())] == ["A1"]
    assert [n["notification_id"] for n in scoped.notifications(req())] == ["NTF-1"]
    assert [a.accident_id for a in scoped.accidents(req("responder", "H2"))] == ["ACC-2"]


def test_assignments_map_only_this_hospitals_incidents():
    notes = DB().notes
    notes[0]["created_at"], notes[0]["status"], notes[0]["payload"] = "2026-01-01", "NEW", {"scene_to_hospital_min": 3.1}
    notes[2]["created_at"], notes[2]["status"], notes[2]["payload"] = "2026-01-02", "ACCEPTED", {}
    notes[1]["created_at"], notes[1]["status"], notes[1]["payload"] = "2026-01-03", "NEW", {}

    class Seeded(DB):
        def __init__(self):
            super().__init__()
            self.notes = notes
    scope.get_db = lambda: Seeded()
    out = scoped.assignments(req())
    assert set(out) == {"ACC-1"}
    assert out["ACC-1"]["hospital"] == "Medanta" and out["ACC-1"]["scene_to_hospital_min"] == 3.1


def test_only_scoped_logins_linked_to_a_hospital_may_call_these():
    assert status_of(scoped.accidents, req("admin", None)) == 403
    assert status_of(scoped.accidents, req(None)) == 403
    assert status_of(scoped.accidents, req("hospital", None)) == 403


def test_hospital_lists_only_its_own_responders_without_hashes():
    auth.add_user("riya", "ambulance-pw1", "responder", "H1", "Medanta", "A1")
    auth.add_user("omar", "ambulance-pw2", "responder", "H2", "Bafna", "A2")
    auth.add_user("medanta", "hospital-pw12", "hospital", "H1", "Medanta")
    out = scoped.my_responders(req("hospital", "H1"))
    assert out == [{"name": "riya"}]
    assert status_of(scoped.my_responders, req("responder", "H1")) == 403
