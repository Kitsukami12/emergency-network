"""Hospital-scoped versions of the list endpoints. The role middleware sends a hospital or
responder login's GET /accidents, /ambulances, /notifications and /assignments here, so the
frontend keeps using the same URLs and simply receives less data. Not meant to be called directly."""
from fastapi import APIRouter, HTTPException, Request

from app.core import auth, scope

router = APIRouter()


def _me(request: Request):
    user = getattr(request.state, "user", None)
    if not user or user["role"] not in ("hospital", "responder") or not user.get("hospital_id"):
        raise HTTPException(403, "This needs a hospital or responder login linked to a hospital.")
    return user


@router.get("/_scoped/accidents")
def accidents(request: Request):
    return scope.incidents(_me(request)["hospital_id"])


@router.get("/_scoped/ambulances")
def ambulances(request: Request):
    return scope.ambulances(_me(request)["hospital_id"])


@router.get("/_scoped/notifications")
def notifications(request: Request):
    return scope.get_db().list_notifications(_me(request)["hospital_id"])


@router.get("/_scoped/assignments")
def assignments(request: Request):
    """accident_id -> this hospital, with the scene-to-hospital time and the notification status."""
    hid = _me(request)["hospital_id"]
    db = scope.get_db()
    hospital = next((h for h in db.list_hospitals() if h["hospital_id"] == hid), None)
    out = {}
    if hospital is None:
        return out
    for n in db.list_notifications(hid):
        cur = out.get(n["accident_id"])
        if cur is None or n["created_at"] > cur["notified_at"]:
            out[n["accident_id"]] = {
                "hospital_id": hid, "hospital": hospital["name"],
                "lat": hospital["lat"], "lon": hospital["lon"],
                "scene_to_hospital_min": (n.get("payload") or {}).get("scene_to_hospital_min"),
                "notification_status": n["status"], "notified_at": n["created_at"]}
    return out


@router.get("/my/responders")
def my_responders(request: Request):
    """The responder logins that belong to this hospital (names only, never password hashes)."""
    user = _me(request)
    if user["role"] != "hospital":
        raise HTTPException(403, "Only a hospital login can list its responders.")
    return [{"name": n} for n, rec in sorted(auth.load_users().items())
            if rec["role"] == "responder" and rec.get("hospital_id") == user["hospital_id"]]
