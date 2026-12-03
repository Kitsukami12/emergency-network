"""Role-based logins: admin, responder, hospital.
Users are stored in data/users.json (gitignored) with scrypt-hashed passwords.
Uses HTTP Basic, so the browser popup, curl and the React login page all work the same way.
Hospital and responder logins belong to one hospital (hospital_id) and only see its data.
Install with install_roles(app, DASHBOARD_PIN) right AFTER the existing require_login middleware."""
import asyncio
import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from pathlib import Path

from app.core import scope
from app.core.config import ROOT
from app.core.roles import ROLES, SCOPED, allowed
from app.core import db

USERS_FILE = Path(os.getenv("USERS_FILE", ROOT / "data" / "users.json"))
NAME_RE = re.compile(r"^[a-z0-9_.-]{2,32}$")
CACHE_TTL_S = 300          # a verified login is remembered this long, so polling stays cheap
MAX_FAILS, FAIL_WINDOW_S = 10, 300

_cache: dict = {}          # sha256(header) -> (expires, mtime, user)
_fails: dict = {}          # username -> [timestamps]


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${h.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, h_hex = stored.split("$")
        h = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(h.hex(), h_hex)
    except (ValueError, binascii.Error):
        return False


def load_users() -> dict:
    try:
        return json.loads(USERS_FILE.read_text())
    except (FileNotFoundError, ValueError):
        return {}


def _save(users: dict) -> None:
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    USERS_FILE.write_text(json.dumps(users, indent=1))
    os.chmod(USERS_FILE, 0o600)


def add_user(name: str, password: str, role: str,
             hospital_id: str | None = None,
             hospital: str | None = None,
             ambulance_id: str | None = None,
             replace: bool = False):
    name = name.strip().lower()
    if not NAME_RE.match(name):
        raise ValueError("username: 2-32 characters, letters, digits, . _ -")
    if role not in ROLES:
        raise ValueError(f"role must be one of {ROLES}")
    if len(password) < 8:
        raise ValueError("password must be at least 8 characters")
    if role in SCOPED and not hospital_id:
        raise ValueError(f"a {role} login must belong to a hospital (use --hospital)")
    users = load_users()
    if name in users and not replace:
        raise ValueError(f"user '{name}' already exists")
    if role == "responder" and not ambulance_id:
        raise ValueError("a responder must be linked to an ambulance")
    scoped = role in SCOPED
    users[name] = {
    "role": role,
    "hospital_id": hospital_id if scoped else None,
    "hospital": hospital if scoped else None,
    "ambulance_id": ambulance_id if role == "responder" else None,
    "hash": hash_password(password),
}
    _save(users)


def set_hospital(name: str, hospital_id: str, hospital: str) -> bool:
    users = load_users()
    rec = users.get(name.strip().lower())
    if rec is None:
        return False
    if rec["role"] not in SCOPED:
        raise ValueError("only hospital and responder logins belong to a hospital")
    rec.update(hospital_id=hospital_id, hospital=hospital)
    _save(users)
    return True

def set_ambulance(name: str, ambulance_id: str) -> bool:
    users = load_users()
    rec = users.get(name.strip().lower())

    if rec is None:
        return False

    if rec["role"] != "responder":
        raise ValueError("only responder accounts can be linked to an ambulance")

    if not any(a.ambulance_id == ambulance_id for a in __import__(
        "app.core.db", fromlist=["list_ambulances"]
    ).list_ambulances()):
        raise ValueError(f"unknown ambulance: {ambulance_id}")

    rec["ambulance_id"] = ambulance_id
    _save(users)
    return True

def remove_user(name: str) -> bool:
    users = load_users()
    if users.pop(name.strip().lower(), None) is None:
        return False
    _save(users)
    return True


def _mtime() -> float:
    try:
        return USERS_FILE.stat().st_mtime
    except FileNotFoundError:
        return 0.0


def authenticate(header: str | None):
    """Basic header -> {'name','role','hospital_id','hospital'} or None. None also means
    'not one of our users', so the request falls through to the existing PIN / camera-key checks."""
    if not header or not header.startswith("Basic "):
        return None
    key = hashlib.sha256(header.encode()).hexdigest()
    hit = _cache.get(key)
    if hit and hit[0] > time.time() and hit[1] == _mtime():
        return hit[2]
    try:
        name, password = base64.b64decode(header[6:]).decode().split(":", 1)
    except (ValueError, binascii.Error, UnicodeDecodeError):
        return None
    name = name.strip().lower()
    rec = load_users().get(name)
    if rec is None:
        return None
    now = time.time()
    recent = [t for t in _fails.get(name, []) if now - t < FAIL_WINDOW_S]
    if len(recent) >= MAX_FAILS:
        return None                                   # temporarily locked after repeated failures
    if not verify_password(password, rec["hash"]):
        _fails[name] = recent + [now]
        return None
    _fails.pop(name, None)
    user = {
    "name": name,
    "role": rec["role"],
    "hospital_id": rec.get("hospital_id"),
    "hospital": rec.get("hospital"),
    "ambulance_id": rec.get("ambulance_id"),
}
    _cache[key] = (now + CACHE_TTL_S, _mtime(), user)
    return user


def install_roles(app, pin: str | None = None):
    """Add the role check in front of the existing PIN middleware (call it right after
    require_login is defined, so this one runs first)."""
    from fastapi import Request
    from fastapi.responses import JSONResponse

    from app.routers import scoped

    app.include_router(scoped.router)

    @app.middleware("http")
    async def role_gate(request: Request, call_next):
        user = authenticate(request.headers.get("authorization"))
        if user is None:
            return await call_next(request)           # PIN login, camera key or 401, as before
        method, path = request.method, request.url.path
        if not allowed(user["role"], method, path):
            return JSONResponse({"detail": f"role '{user['role']}' may not {method} {path}"},
                                status_code=403)
        verdict = await asyncio.to_thread(scope.check, user, method, path)
        if verdict["action"] == "deny":
            return JSONResponse({"detail": verdict["detail"]}, status_code=verdict["status"])
        if verdict["action"] == "rewrite":            # same URL for the app, less data for this login
            request.scope["path"] = verdict["path"]
            request.scope["raw_path"] = verdict["path"].encode()
        request.state.user = user
        if pin:                                       # hand over to the existing check as the PIN user
            token = "Basic " + base64.b64encode(f"{user['name']}:{pin}".encode()).decode()
            headers = [(k, v) for k, v in request.scope["headers"] if k != b"authorization"]
            request.scope["headers"] = headers + [(b"authorization", token.encode())]
        return await call_next(request)

    @app.get("/auth/me")
    def auth_me(request: Request):
        return getattr(request.state, "user", None) or {
            "name": "pin-login", "role": "admin", "hospital_id": None, "hospital": None}
