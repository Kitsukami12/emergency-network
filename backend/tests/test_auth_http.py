"""Whole-app checks of the role logins and hospital scoping, through a real FastAPI app."""
import base64

import pytest

pytest.importorskip("httpx")
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core import auth, scope
from app.core.enums import AccidentStatus as S

PIN = "letmein-pin"


def basic(name, pw):
    return {"Authorization": "Basic " + base64.b64encode(f"{name}:{pw}".encode()).decode()}


class Acc(BaseModel):
    accident_id: str
    status: S
    assigned_ambulance_id: str | None = None
    frame_path: str | None = None


class Amb(BaseModel):
    ambulance_id: str


class FakeDB:
    def list_notifications(self, hospital_id=None):
        notes = [{"notification_id": "NTF-1", "accident_id": "ACC-1", "hospital_id": "H1", "status": "NEW", "created_at": "1"},
                 {"notification_id": "NTF-2", "accident_id": "ACC-2", "hospital_id": "H2", "status": "NEW", "created_at": "2"},
                 {"notification_id": "NTF-3", "accident_id": "ACC-3", "hospital_id": "H1", "status": "NEW", "created_at": "3"}]
        return [n for n in notes if hospital_id in (None, n["hospital_id"])]

    def list_accidents(self):
        return [Acc(accident_id="ACC-1", status=S.AMBULANCE_ASSIGNED, assigned_ambulance_id="A1", frame_path="x/s1.jpg"),
                Acc(accident_id="ACC-2", status=S.EN_ROUTE, assigned_ambulance_id="A2", frame_path="x/s2.jpg"),
                Acc(accident_id="ACC-3", status=S.RESOLVED, assigned_ambulance_id="A3", frame_path="x/s3.jpg")]

    def list_ambulances(self):
        return [Amb(ambulance_id=i) for i in ("A1", "A2", "A3", "A4")]

    def list_hospitals(self):
        return [{"hospital_id": "H1", "name": "Medanta", "lat": 1.0, "lon": 2.0, "is_major": True},
                {"hospital_id": "H2", "name": "Bafna", "lat": 3.0, "lon": 4.0, "is_major": True}]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_FILE", tmp_path / "users.json")
    monkeypatch.setattr(scope, "get_db", lambda: FakeDB())
    auth._cache.clear(); auth._fails.clear()
    auth.add_user("root", "admin-password1", "admin")
    auth.add_user("riya", "ambulance-pw1", "responder", "H1", "Medanta")
    auth.add_user("omar", "ambulance-pw2", "responder", "H2", "Bafna")
    auth.add_user("medanta", "hospital-pw12", "hospital", "H1", "Medanta")
    auth.add_user("lost", "hospital-pw13", "hospital", "H1", "Medanta")
    auth.set_hospital("lost", "", "")            # a login that is not linked to a hospital

    app = FastAPI()

    @app.middleware("http")                      # stand-in for the project's existing PIN check
    async def require_login(request: Request, call_next):
        if request.url.path == "/health":
            return await call_next(request)
        h = request.headers.get("authorization", "")
        if h.startswith("Basic ") and base64.b64decode(h[6:]).decode().split(":", 1)[1] == PIN:
            return await call_next(request)
        return JSONResponse({"detail": "Login required"}, status_code=401,
                            headers={"WWW-Authenticate": 'Basic realm="x"'})

    auth.install_roles(app, PIN)

    # the project's own (unscoped) endpoints, reduced to markers
    @app.get("/accidents")
    def accidents(): return ["EVERYTHING"]
    @app.get("/ambulances")
    def ambulances(): return ["EVERYTHING"]
    @app.get("/notifications")
    def notes(): return ["EVERYTHING"]
    @app.get("/hospitals")
    def hospitals(): return ["all hospitals"]
    @app.get("/accidents/{i}/media")
    def media(i: str): return {"media": i}
    @app.post("/accidents/{i}/advance")
    def adv(i: str): return {"advanced": i}
    @app.post("/notifications/{nid}/status")
    def ntf(nid: str): return {"updated": nid}
    @app.post("/demo/reset")
    def reset(): return {"status": "reset"}
    @app.get("/health")
    def health(): return {"status": "ok"}
    return TestClient(app)


def ids(r, key="accident_id"):
    return sorted(x[key] for x in r.json())


def test_no_login_is_401_and_wrong_password_is_401(client):
    assert client.get("/accidents").status_code == 401
    assert client.get("/accidents", headers=basic("riya", "wrong")).status_code == 401
    assert client.get("/health").status_code == 200


def test_legacy_pin_and_admin_see_everything(client):
    for h in (basic("anyone", PIN), basic("root", "admin-password1")):
        assert client.get("/accidents", headers=h).json() == ["EVERYTHING"]
        assert client.post("/demo/reset", headers=h).status_code == 200
    assert client.get("/auth/me", headers=basic("anyone", PIN)).json()["role"] == "admin"


def test_hospital_gets_only_its_own_data_through_the_same_urls(client):
    h = basic("medanta", "hospital-pw12")
    assert ids(client.get("/accidents", headers=h)) == ["ACC-1", "ACC-3"]
    assert ids(client.get("/ambulances", headers=h), "ambulance_id") == ["A1"]
    assert ids(client.get("/notifications", headers=h), "notification_id") == ["NTF-1", "NTF-3"]
    assert set(client.get("/assignments", headers=h).json()) == {"ACC-1", "ACC-3"}
    me = client.get("/auth/me", headers=h).json()
    assert me["role"] == "hospital" and me["hospital_id"] == "H1" and me["hospital"] == "Medanta"


def test_hospital_cannot_reach_other_hospitals_or_admin_things(client):
    h = basic("medanta", "hospital-pw12")
    assert client.get("/accidents/ACC-1/media", headers=h).status_code == 200
    assert client.get("/accidents/ACC-2/media", headers=h).status_code == 404
    assert client.post("/notifications/NTF-1/status", headers=h, json={"status": "ACCEPTED"}).status_code == 200
    assert client.post("/notifications/NTF-2/status", headers=h, json={"status": "ACCEPTED"}).status_code == 404
    assert client.post("/demo/reset", headers=h).status_code == 403
    assert client.post("/accidents/ACC-1/advance", headers=h).status_code == 403
    assert client.get("/_scoped/accidents", headers=h).status_code == 403
    assert client.get("/hospitals", headers=h).json() == ["all hospitals"]


def test_hospital_lists_only_its_own_responders(client):
    assert client.get("/my/responders", headers=basic("medanta", "hospital-pw12")).json() == [{"name": "riya"}]
    assert client.get("/my/responders", headers=basic("riya", "ambulance-pw1")).status_code == 403


def test_responder_works_only_on_its_hospitals_incidents(client):
    h = basic("riya", "ambulance-pw1")
    assert ids(client.get("/accidents", headers=h)) == ["ACC-1", "ACC-3"]
    assert client.post("/accidents/ACC-1/advance", headers=h).status_code == 200
    assert client.post("/accidents/ACC-2/advance", headers=h).status_code == 404
    assert client.get("/notifications", headers=h).status_code == 403
    assert client.post("/demo/reset", headers=h).status_code == 403
    assert ids(client.get("/accidents", headers=basic("omar", "ambulance-pw2"))) == ["ACC-2"]


def test_login_not_linked_to_a_hospital_sees_nothing(client):
    h = basic("lost", "hospital-pw13")
    r = client.get("/accidents", headers=h)
    assert r.status_code == 403 and "set-hospital" in r.json()["detail"]
    assert client.get("/auth/me", headers=h).status_code == 200
