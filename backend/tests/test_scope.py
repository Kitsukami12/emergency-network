from types import SimpleNamespace

import pytest

from app.core import scope
from app.core.enums import AccidentStatus as S


def acc(i, status, amb, frame):
    return SimpleNamespace(accident_id=i, status=status, assigned_ambulance_id=amb,
                           frame_path=f"results/frames/{frame}.jpg")


class FakeDB:
    def __init__(self):
        self.notes = [
            {"notification_id": "NTF-1", "accident_id": "ACC-1", "hospital_id": "H1"},
            {"notification_id": "NTF-2", "accident_id": "ACC-2", "hospital_id": "H2"},
            {"notification_id": "NTF-3", "accident_id": "ACC-3", "hospital_id": "H1"},
        ]
        self.accs = [acc("ACC-1", S.AMBULANCE_ASSIGNED, "A1", "s1"),
                     acc("ACC-2", S.EN_ROUTE, "A2", "s2"),
                     acc("ACC-3", S.RESOLVED, "A3", "s3")]
        self.ambs = [SimpleNamespace(ambulance_id=i) for i in ("A1", "A2", "A3", "A4")]

    def list_notifications(self, hospital_id=None):
        return [n for n in self.notes if hospital_id in (None, n["hospital_id"])]

    def list_accidents(self):
        return self.accs

    def list_ambulances(self):
        return self.ambs


DB = FakeDB()


def user(role="hospital", hid="H1"):
    return {"name": "u", "role": role, "hospital_id": hid, "hospital": "x"}


def check(u, method, path):
    return scope.check(u, method, path, DB)


def test_hospital_sees_only_incidents_it_was_notified_about():
    assert [a.accident_id for a in scope.incidents("H1", DB)] == ["ACC-1"]
    assert [a.accident_id for a in scope.incidents("H2", DB)] == ["ACC-2"]
    assert scope.incidents("H9", DB) == []


def test_ambulances_are_only_those_assigned_to_its_active_incidents():
    assert [m.ambulance_id for m in scope.ambulances("H1", DB)] == ["A1"]     # A3's incident is resolved
    assert [m.ambulance_id for m in scope.ambulances("H2", DB)] == ["A2"]
    assert scope.ambulances("H9", DB) == []


def test_admin_and_unscoped_roles_are_untouched():
    assert check({"role": "admin", "hospital_id": None}, "GET", "/accidents") == {"action": "allow"}
    assert check(user(), "GET", "/auth/me") == {"action": "allow"}


@pytest.mark.parametrize("role,path", [(r, p) for r in ("hospital", "responder")
                                       for p in ("/accidents", "/ambulances", "/notifications", "/assignments")])
def test_list_endpoints_are_rewritten_to_scoped_versions(role, path):
    assert check(user(role), "GET", path) == {"action": "rewrite", "path": "/_scoped" + path}


def test_other_hospitals_incidents_are_hidden_as_not_found():
    assert check(user(), "GET", "/accidents/ACC-1")["action"] == "allow"
    assert check(user(), "GET", "/accidents/ACC-1/media")["action"] == "allow"
    for p in ("/accidents/ACC-2", "/accidents/ACC-2/media", "/accidents/ACC-404"):
        v = check(user(), "GET", p)
        assert v["action"] == "deny" and v["status"] == 404
    assert check(user("responder"), "POST", "/accidents/ACC-1/advance")["action"] == "deny"
    v = check(user("responder"), "POST", "/accidents/ACC-2/advance")
    assert v["action"] == "deny" and v["status"] == 404
    assert check(user("responder", "H2"), "POST", "/accidents/ACC-2/advance")["action"] == "deny"


def test_notification_status_only_for_own_notifications():
    assert check(user(), "POST", "/notifications/NTF-1/status")["action"] == "allow"
    v = check(user(), "POST", "/notifications/NTF-2/status")
    assert v["action"] == "deny" and v["status"] == 404


def test_recordings_are_limited_to_own_incidents():
    assert check(user(), "GET", "/frames/s1.jpg")["action"] == "allow"
    assert check(user(), "GET", "/clips/s1.mp4")["action"] == "allow"
    assert check(user(), "GET", "/clips/s3.mp4")["status"] == 404
    for p in ("/frames/s2.jpg", "/clips/s2.mp4", "/clips/nothing.mp4"):
        assert check(user(), "GET", p)["status"] == 404


def test_login_not_linked_to_a_hospital_is_refused_with_instructions():
    v = check(user("hospital", None), "GET", "/accidents")
    assert v["action"] == "deny" and v["status"] == 403 and "set-hospital" in v["detail"]
    assert check(user("hospital", None), "GET", "/auth/me") == {"action": "allow"}


def test_shared_reference_data_is_not_restricted():
    for p in ("/hospitals", "/route"):
        assert check(user(), "GET", p) == ({"action": "rewrite", "path": "/_scoped/hospitals"} if p == "/hospitals" else {"action": "allow"})
