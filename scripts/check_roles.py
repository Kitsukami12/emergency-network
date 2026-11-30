"""Try each login against the running backend and show what it can and cannot see.
Nothing here changes any data. Run from the project root with the backend running:
  python scripts/check_roles.py
You are asked for each username and password, so nothing has to be typed on the command line."""
import base64
import getpass

import requests

API = "http://127.0.0.1:8000"


def call(user, pw, method, path):
    token = base64.b64encode(f"{user}:{pw}".encode()).decode()
    return requests.request(method, API + path, headers={"Authorization": "Basic " + token}, timeout=15)


def ids(r, key):
    if not r.ok:
        return f"HTTP {r.status_code} {r.text[:80]}"
    try:
        return [x[key] for x in r.json()]
    except Exception:
        return f"unexpected reply: {r.text[:80]}"


logins = {}
for role in ("admin", "hospital", "responder"):
    name = input(f"{role} username (blank to skip): ").strip()
    if name:
        logins[role] = (name, getpass.getpass(f"  password for {name}: "))

for role, (u, p) in logins.items():
    me = call(u, p, "GET", "/auth/me")
    print(f"\n== {role} login '{u}'")
    if me.status_code == 401:
        print("   /auth/me -> 401: wrong username or password, or the backend is not running the new code.")
        print("   Reset it with: PYTHONPATH=backend python scripts/make_user.py passwd " + u)
        continue
    print("   /auth/me ->", me.status_code, me.text[:160])
    acc = call(u, p, "GET", "/accidents")
    print("   incidents it sees:", ids(acc, "accident_id"))
    print("   ambulances it sees:", ids(call(u, p, "GET", "/ambulances"), "ambulance_id"))
    if role == "hospital":
        print("   its notifications:", ids(call(u, p, "GET", "/notifications"), "notification_id"))
        print("   its responders:", call(u, p, "GET", "/my/responders").text[:160])
    if role != "admin":
        r = call(u, p, "POST", "/accidents/ACC-NOT-A-REAL-ONE/advance")
        print(f"   try to advance an incident -> {r.status_code}",
              "(refused, as it should be for a hospital)" if role == "hospital" and r.status_code == 403
              else "(not found, as it should be for a responder)" if role == "responder" and r.status_code == 404
              else "<- unexpected")
        print("   /_scoped/accidents called directly ->", call(u, p, "GET", "/_scoped/accidents").status_code, "(should be 403)")
    else:
        print("   incidents in total:", len(acc.json()) if acc.ok else "?")
