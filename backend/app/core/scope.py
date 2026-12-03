
"""Which data a hospital or responder login may see: only what belongs to its own hospital.

An incident belongs to a hospital when the system notified that hospital.
A hospital sees its notified incidents and currently assigned ambulances.
A responder sees only active incidents assigned to their linked ambulance.

Hospitals may accept or decline notifications. Responders may move their
assigned incidents along.
"""
import re
from pathlib import Path

from app.core.enums import AccidentStatus
from app.core.roles import SCOPED


ACTIVE = (
    AccidentStatus.AMBULANCE_ASSIGNED,
    AccidentStatus.EN_ROUTE,
    AccidentStatus.ARRIVED,
)

REWRITES = {
    "/accidents": "/_scoped/accidents",
    "/ambulances": "/_scoped/ambulances",
    "/notifications": "/_scoped/notifications",
    "/assignments": "/_scoped/assignments",
    "/hospitals": "/_scoped/hospitals",
}

_ACC = re.compile(r"^/accidents/([^/]+)(?:/(?:media|advance|status))?$")
_NTF = re.compile(r"^/notifications/([^/]+)/status$")
_FILE = re.compile(r"^/(?:frames|clips)/([^/]+)$")


def get_db():
    from app.core import db
    return db


def incidents(hospital_id, db=None):
    db = db or get_db()

    ids = {
        n["accident_id"]
        for n in db.list_notifications(hospital_id)
    }

    return [
        a for a in db.list_accidents()
        if a.accident_id in ids
        and a.status != AccidentStatus.RESOLVED
    ]


def responder_incidents(user, db=None):
    db = db or get_db()
    ambulance_id = user.get("ambulance_id")

    if not ambulance_id:
        return []

    return [
        a for a in incidents(user["hospital_id"], db)
        if a.assigned_ambulance_id == ambulance_id
        and a.status in ACTIVE
    ]


def visible_incidents(user, db=None):
    if user["role"] == "responder":
        return responder_incidents(user, db)

    return incidents(user["hospital_id"], db)


def ambulances(hospital_id, db=None):
    db = db or get_db()

    busy = {
        a.assigned_ambulance_id
        for a in incidents(hospital_id, db)
        if a.assigned_ambulance_id
        and a.status in ACTIVE
    }

    return [
        m for m in db.list_ambulances()
        if m.ambulance_id in busy
    ]


def _deny(status, detail):
    return {
        "action": "deny",
        "status": status,
        "detail": detail,
    }


def check(user, method, path, db=None):
    """Decide whether a scoped user's request is allowed or rewritten."""

    if user["role"] not in SCOPED or path == "/auth/me":
        return {"action": "allow"}

    hid = user.get("hospital_id")

    if not hid:
        return _deny(
            403,
            "This login is not linked to a hospital yet. "
            "An admin can fix it with: "
            "scripts/make_user.py set-hospital NAME HOSPITAL",
        )

    if method == "GET" and path in REWRITES:
        return {
            "action": "rewrite",
            "path": REWRITES[path],
        }

    db = db or get_db()

    if (m := _ACC.match(path)):
        visible_ids = {
            a.accident_id
            for a in visible_incidents(user, db)
        }

        if m.group(1) not in visible_ids:
            return _deny(404, "Accident not found")

    elif (m := _NTF.match(path)):
        notification_ids = {
            n["notification_id"]
            for n in db.list_notifications(hid)
        }

        if m.group(1) not in notification_ids:
            return _deny(404, "Notification not found")

    elif (m := _FILE.match(path)):
        visible_stems = {
            Path(a.frame_path).stem
            for a in visible_incidents(user, db)
            if a.frame_path
        }

        if Path(m.group(1)).stem not in visible_stems:
            return _deny(404, "Not found")

    return {"action": "allow"}
