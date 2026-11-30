"""Which data a hospital or responder login may see: only what belongs to its own hospital.

An incident belongs to a hospital when the system notified that hospital about it (the nearest
major hospital by road time). A login sees:
  - those incidents, their recordings and their notifications
  - the ambulances currently assigned to those incidents (not the whole fleet)
Responders may also move those incidents along; hospitals may only accept or decline them.
The decision logic is plain Python, so it is tested without the web server."""
import re
from pathlib import Path

from app.core.enums import AccidentStatus
from app.core.roles import SCOPED

ACTIVE = (AccidentStatus.AMBULANCE_ASSIGNED, AccidentStatus.EN_ROUTE, AccidentStatus.ARRIVED)
REWRITES = {"/accidents": "/_scoped/accidents", "/ambulances": "/_scoped/ambulances",
            "/notifications": "/_scoped/notifications", "/assignments": "/_scoped/assignments"}
_ACC = re.compile(r"^/accidents/([^/]+)(?:/(?:media|advance|status))?$")
_NTF = re.compile(r"^/notifications/([^/]+)/status$")
_FILE = re.compile(r"^/(?:frames|clips)/([^/]+)$")


def get_db():
    from app.core import db
    return db


def incidents(hospital_id, db=None):
    db = db or get_db()
    ids = {n["accident_id"] for n in db.list_notifications(hospital_id)}
    return [a for a in db.list_accidents() if a.accident_id in ids]


def ambulances(hospital_id, db=None):
    db = db or get_db()
    busy = {a.assigned_ambulance_id for a in incidents(hospital_id, db)
            if a.assigned_ambulance_id and a.status in ACTIVE}
    return [m for m in db.list_ambulances() if m.ambulance_id in busy]


def _deny(status, detail):
    return {"action": "deny", "status": status, "detail": detail}


def check(user, method, path, db=None):
    """Decide what happens to a request from a logged-in user:
    {'action': 'allow'} | {'action': 'rewrite', 'path': ...} | {'action': 'deny', 'status', 'detail'}"""
    if user["role"] not in SCOPED or path == "/auth/me":
        return {"action": "allow"}
    hid = user.get("hospital_id")
    if not hid:
        return _deny(403, "This login is not linked to a hospital yet. "
                          "An admin can fix it with: scripts/make_user.py set-hospital NAME HOSPITAL")
    if method == "GET" and path in REWRITES:
        return {"action": "rewrite", "path": REWRITES[path]}
    db = db or get_db()
    if (m := _ACC.match(path)):
        if m.group(1) not in {a.accident_id for a in incidents(hid, db)}:
            return _deny(404, "Accident not found")
    elif (m := _NTF.match(path)):
        if m.group(1) not in {n["notification_id"] for n in db.list_notifications(hid)}:
            return _deny(404, "Notification not found")
    elif (m := _FILE.match(path)):
        stems = {Path(a.frame_path).stem for a in incidents(hid, db) if a.frame_path}
        if Path(m.group(1)).stem not in stems:
            return _deny(404, "Not found")
    return {"action": "allow"}
