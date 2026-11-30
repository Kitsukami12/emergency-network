"""Manage logins.  Run from the project root with PYTHONPATH=backend.
  python scripts/make_user.py hospitals                       (ids of hospitals that get notifications)
  python scripts/make_user.py add NAME admin
  python scripts/make_user.py add NAME hospital  --hospital H011        (id, or part of the name)
  python scripts/make_user.py add NAME responder --hospital H011        (a crew that belongs to it)
  python scripts/make_user.py set-hospital NAME H011                    (fix an existing login)
  python scripts/make_user.py passwd NAME | remove NAME | list
Hospital and responder logins only see the incidents that hospital was notified about, and the
ambulances assigned to them. Passwords are asked for, never typed on the command line."""
import argparse
import getpass
import sys

from app.core import auth, db
from app.core.roles import ROLES

ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
a = sub.add_parser("add"); a.add_argument("name"); a.add_argument("role", choices=ROLES); a.add_argument("--hospital")
s = sub.add_parser("set-hospital"); s.add_argument("name"); s.add_argument("hospital")
p = sub.add_parser("passwd"); p.add_argument("name")
r = sub.add_parser("remove"); r.add_argument("name")
sub.add_parser("list")
sub.add_parser("hospitals")
args = ap.parse_args()


def resolve_hospital(query):
    """Hospital id or a unique part of its name -> (id, name)."""
    hospitals = db.list_hospitals()
    exact = [h for h in hospitals if h["hospital_id"].lower() == query.lower()]
    found = exact or [h for h in hospitals if query.lower() in h["name"].lower()]
    if len(found) != 1:
        shown = "\n".join(f"  {h['hospital_id']}  {h['name']}" for h in found[:10]) or "  (none)"
        sys.exit(f"{query!r} matches {len(found)} hospitals, need exactly one:\n{shown}\n"
                 "Use the id from: make_user.py hospitals")
    h = found[0]
    if not h.get("is_major"):
        print(f"note: {h['name']} is not a 'major' hospital, so it never receives notifications "
              "and this login will see no incidents.")
    return h["hospital_id"], h["name"]


def ask():
    pw = getpass.getpass("password (min 8 characters): ")
    if pw != getpass.getpass("again: "):
        sys.exit("passwords differ")
    return pw


try:
    if args.cmd == "hospitals":
        counts = {}
        for n in db.list_notifications():
            counts[n["hospital_id"]] = counts.get(n["hospital_id"], 0) + 1
        majors = [h for h in db.list_hospitals() if h.get("is_major")]
        print("Hospitals that can receive notifications (id, notifications so far, name):")
        for h in sorted(majors, key=lambda h: (-counts.get(h["hospital_id"], 0), h["name"])):
            print(f"  {h['hospital_id']:<6}{counts.get(h['hospital_id'], 0):>4}  {h['name']}")
    elif args.cmd == "add":
        hid = hname = None
        if args.role != "admin":
            if not args.hospital:
                sys.exit(f"a {args.role} login needs --hospital (see: make_user.py hospitals)")
            hid, hname = resolve_hospital(args.hospital)
        auth.add_user(args.name, ask(), args.role, hid, hname)
        print(f"added {args.name} ({args.role})" + (f" at {hname} [{hid}]" if hid else ""))
    elif args.cmd == "set-hospital":
        hid, hname = resolve_hospital(args.hospital)
        print(f"{args.name} now belongs to {hname} [{hid}]" if auth.set_hospital(args.name, hid, hname)
              else "no such user")
    elif args.cmd == "passwd":
        u = auth.load_users().get(args.name.lower())
        if not u:
            sys.exit("no such user")
        auth.add_user(args.name, ask(), u["role"], u.get("hospital_id"), u.get("hospital"), replace=True)
        print("password changed")
    elif args.cmd == "remove":
        print("removed" if auth.remove_user(args.name) else "no such user")
    else:
        for n, u in sorted(auth.load_users().items()):
            where = f"{u.get('hospital') or '?'} [{u.get('hospital_id') or 'not linked'}]" if u["role"] != "admin" else ""
            print(f"{n:<20}{u['role']:<12}{where}")
except ValueError as e:
    sys.exit(str(e))
