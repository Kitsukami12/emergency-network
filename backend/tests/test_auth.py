import base64

import pytest

from app.core import auth
from app.core.roles import allowed


@pytest.fixture(autouse=True)
def temp_users(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_FILE", tmp_path / "users.json")
    auth._cache.clear()
    auth._fails.clear()


def basic(name, pw):
    return "Basic " + base64.b64encode(f"{name}:{pw}".encode()).decode()


def test_password_is_hashed_and_verifies():
    stored = auth.hash_password("correct horse")
    assert "correct horse" not in stored
    assert auth.verify_password("correct horse", stored)
    assert not auth.verify_password("wrong", stored)


def test_add_user_validation():
    with pytest.raises(ValueError):
        auth.add_user("a", "longenough1", "admin")                       # name too short
    with pytest.raises(ValueError):
        auth.add_user("bob", "short", "admin")                            # password too short
    with pytest.raises(ValueError):
        auth.add_user("bob", "longenough1", "boss")                       # unknown role
    auth.add_user("bob", "longenough1", "admin")
    with pytest.raises(ValueError):
        auth.add_user("bob", "longenough1", "admin")                      # duplicate


def test_hospital_and_responder_must_belong_to_a_hospital():
    with pytest.raises(ValueError):
        auth.add_user("riya", "ambulance-pw1", "responder")
    with pytest.raises(ValueError):
        auth.add_user("medanta", "hospital-pw12", "hospital")
    auth.add_user("riya", "ambulance-pw1", "responder", "H1", "Medanta", "A1")
    auth.add_user("root", "admin-password1", "admin", "H1", "Medanta")     # admin ignores affiliation
    users = auth.load_users()
    assert users["riya"]["hospital_id"] == "H1" and users["root"]["hospital_id"] is None


def test_authenticate_returns_the_affiliation():
    auth.add_user("riya", "ambulance-pw1", "responder", "H1", "Medanta", "A1")
    u = auth.authenticate(basic("riya", "ambulance-pw1"))
    assert u == {"name": "riya", "role": "responder", "hospital_id": "H1", "hospital": "Medanta", "ambulance_id": "A1"}
    assert auth.authenticate(basic("riya", "nope")) is None
    assert auth.authenticate(basic("ghost", "ambulance-pw1")) is None
    assert auth.authenticate(None) is None and auth.authenticate("Bearer abc") is None


def test_old_style_record_without_hospital_id_still_logs_in_but_is_unlinked():
    auth.add_user("old", "longenough1", "admin")
    users = auth.load_users()
    users["old"].update(role="hospital", hospital="Medanta")
    users["old"].pop("hospital_id")
    auth._save(users)
    u = auth.authenticate(basic("old", "longenough1"))
    assert u["role"] == "hospital" and u["hospital_id"] is None


def test_set_hospital_moves_a_login_and_refuses_admins():
    auth.add_user("riya", "ambulance-pw1", "responder", "H1", "Medanta", "A1")
    auth.add_user("root", "admin-password1", "admin")
    assert auth.set_hospital("riya", "H2", "Bafna")
    assert auth.authenticate(basic("riya", "ambulance-pw1"))["hospital_id"] == "H2"   # cache refreshed
    assert not auth.set_hospital("ghost", "H2", "Bafna")
    with pytest.raises(ValueError):
        auth.set_hospital("root", "H2", "Bafna")


def test_lockout_after_repeated_failures():
    auth.add_user("riya", "ambulance-pw1", "responder", "H1", "Medanta", "A1")
    for _ in range(auth.MAX_FAILS):
        auth.authenticate(basic("riya", "bad"))
    assert auth.authenticate(basic("riya", "ambulance-pw1")) is None


def test_removed_user_stops_working():
    auth.add_user("riya", "ambulance-pw1", "responder", "H1", "Medanta", "A1")
    h = basic("riya", "ambulance-pw1")
    assert auth.authenticate(h)
    auth.remove_user("riya")
    assert auth.authenticate(h) is None


def test_role_permissions():
    assert allowed("admin", "POST", "/demo/reset")
    assert allowed("admin", "POST", "/dispatch")
    for role in ("responder", "hospital"):
        assert not allowed(role, "POST", "/demo/reset")
        assert not allowed(role, "POST", "/dispatch")
        assert not allowed(role, "POST", "/accidents")
        assert allowed(role, "GET", "/accidents") and allowed(role, "GET", "/ambulances")
        assert allowed(role, "GET", "/accidents/ACC-1/media") and allowed(role, "GET", "/route")
        assert allowed(role, "GET", "/auth/me")
    assert allowed("responder", "POST", "/accidents/ACC-1/advance")
    assert allowed("responder", "PATCH", "/accidents/ACC-1/status")
    assert not allowed("responder", "GET", "/notifications")
    assert not allowed("responder", "POST", "/notifications/NTF-1/status")
    assert not allowed("responder", "GET", "/my/responders")
    assert allowed("hospital", "GET", "/notifications")
    assert allowed("hospital", "POST", "/notifications/NTF-1/status")
    assert allowed("hospital", "GET", "/my/responders")
    assert not allowed("hospital", "POST", "/accidents/ACC-1/advance")
    assert not allowed("hospital", "PATCH", "/accidents/ACC-1/status")
    assert not allowed("hospital", "GET", "/_scoped/accidents")
    assert not allowed("responder", "GET", "/_scoped/ambulances")
