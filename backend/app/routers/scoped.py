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
    return scope.visible_incidents(_me(request))

@router.get("/_scoped/ambulances")
def ambulances(request: Request):
    user = _me(request)

    if user["role"] == "responder":
        ambulance_id = user.get("ambulance_id")
        if not ambulance_id:
            return []

        return [
            a for a in scope.get_db().list_ambulances()
            if a.ambulance_id == ambulance_id
        ]

    return scope.ambulances(user["hospital_id"])

@router.get("/_scoped/notifications")
def notifications(request: Request):
    user = _me(request)
    db = scope.get_db()

    active_ids = set()

    for accident in db.list_accidents():
        status = getattr(accident.status, "value", accident.status)

        if status != "RESOLVED":
            active_ids.add(accident.accident_id)

    notifications = db.list_notifications(user["hospital_id"])

    return [
        notification
        for notification in notifications
        if notification["accident_id"] in active_ids
    ]



@router.get("/_scoped/assignments")
def assignments(request: Request):
    """Return assignment details for incidents visible to this user."""
    user = _me(request)
    hid = user["hospital_id"]
    db = scope.get_db()

    hospital = next(
        (h for h in db.list_hospitals() if h["hospital_id"] == hid),
        None
    )

    if hospital is None:
        return {}

    visible_ids = {
        a.accident_id
        for a in scope.visible_incidents(user, db)
    }

    out = {}

    for n in db.list_notifications(hid):
        if n["accident_id"] not in visible_ids:
            continue

        cur = out.get(n["accident_id"])

        if cur is None or n["created_at"] > cur["notified_at"]:
            out[n["accident_id"]] = {
                "hospital_id": hid,
                "hospital": hospital["name"],
                "lat": hospital["lat"],
                "lon": hospital["lon"],
                "scene_to_hospital_min": (
                    n.get("payload") or {}
                ).get("scene_to_hospital_min"),
                "notification_status": n["status"],
                "notified_at": n["created_at"]
            }

    return out


@router.get("/my/responders")
def my_responders(request: Request):
    """The responder logins that belong to this hospital (names only, never password hashes)."""
    user = _me(request)
    if user["role"] != "hospital":
        raise HTTPException(403, "Only a hospital login can list its responders.")
    return [{"name": n} for n, rec in sorted(auth.load_users().items())
            if rec["role"] == "responder" and rec.get("hospital_id") == user["hospital_id"]]

@router.get("/_scoped/hospitals")
def hospitals(request: Request):
    user = _me(request)
    return [
        h for h in scope.get_db().list_hospitals()
        if h["hospital_id"] == user["hospital_id"]
    ]