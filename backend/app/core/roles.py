"""What each role may do. Edit RULES to change permissions: (HTTP method, path regex).
Hospital and responder logins are also limited to data that belongs to their own hospital;
that part lives in app/core/scope.py."""
import re

ROLES = ("admin", "responder", "hospital")
SCOPED = ("responder", "hospital")          # logins that belong to one hospital

_VIEW = [
    ("GET", r"^/(accidents|ambulances|hospitals|assignments|route)$"),
    ("GET", r"^/accidents/[^/]+(/media)?$"),
    ("GET", r"^/(frames|clips)/[^/]+$"),
]

RULES = {
    # admin: everything (handled in allowed())
    "responder": _VIEW + [
        ("POST", r"^/accidents/[^/]+/advance$"),                 # move an incident along its journey
        ("PATCH", r"^/accidents/[^/]+/status$"),
    ],
    "hospital": _VIEW + [
        ("GET", r"^/(notifications|my/responders|portal)$"),
        ("POST", r"^/notifications/[^/]+/status$"),              # accept, decline, acknowledge
    ],
}


def allowed(role: str, method: str, path: str) -> bool:
    if path == "/auth/me" and method == "GET":
        return True                                              # every logged-in role
    if role == "admin":
        return True
    return any(method == m and re.match(p, path) for m, p in RULES.get(role, []))
