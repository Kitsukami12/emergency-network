
"""Manage logins. Run from the project root with PYTHONPATH=backend.

Examples:
  python scripts/make_user.py hospitals
  python scripts/make_user.py add NAME admin
  python scripts/make_user.py add NAME hospital --hospital H011
  python scripts/make_user.py add NAME responder --hospital H011 --ambulance AMB-001
  python scripts/make_user.py set-hospital NAME H011
  python scripts/make_user.py set-ambulance NAME AMB-002
  python scripts/make_user.py passwd NAME
  python scripts/make_user.py remove NAME
  python scripts/make_user.py list

Passwords are prompted for, never passed on the command line.
"""

import argparse
import getpass
import sys

from app.core import auth, db
from app.core.roles import ROLES


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)

a = sub.add_parser("add")
a.add_argument("name")
a.add_argument("role", choices=ROLES)
a.add_argument("--hospital")
a.add_argument("--ambulance")

s = sub.add_parser("set-hospital")
s.add_argument("name")
s.add_argument("hospital")

sa = sub.add_parser("set-ambulance")
sa.add_argument("name")
sa.add_argument("ambulance")

p = sub.add_parser("passwd")
p.add_argument("name")

r = sub.add_parser("remove")
r.add_argument("name")

sub.add_parser("list")
sub.add_parser("hospitals")

args = ap.parse_args()


def resolve_hospital(query):
    """Hospital ID or unique part of its name -> (id, name)."""
    hospitals = db.list_hospitals()

    exact = [
        h for h in hospitals
        if h["hospital_id"].lower() == query.lower()
    ]
    found = exact or [
        h for h in hospitals
        if query.lower() in h["name"].lower()
    ]

    if len(found) != 1:
        shown = "\n".join(
            f"  {h['hospital_id']}  {h['name']}"
            for h in found[:10]
        ) or "  (none)"

        sys.exit(
            f"{query!r} matches {len(found)} hospitals, need exactly one:\n"
            f"{shown}\n"
            "Use an ID from: make_user.py hospitals"
        )

    h = found[0]

    if not h.get("is_major"):
        print(
            f"note: {h['name']} is not a major hospital, "
            "so it will not receive notifications."
        )

    return h["hospital_id"], h["name"]


def ambulance_field(ambulance, field):
    """Support both dictionary and Pydantic ambulance objects."""
    if isinstance(ambulance, dict):
        return ambulance.get(field)
    return getattr(ambulance, field, None)


def resolve_ambulance(query):
    """Resolve an exact ambulance ID."""
    ambulances = db.list_ambulances()

    found = [
        ambulance for ambulance in ambulances
        if str(ambulance_field(ambulance, "ambulance_id")).lower()
        == query.lower()
    ]

    if len(found) != 1:
        available = "\n".join(
            f"  {ambulance_field(item, 'ambulance_id')}"
            for item in ambulances
        ) or "  (none)"

        sys.exit(
            f"Ambulance {query!r} was not found.\n"
            f"Available ambulance IDs:\n{available}"
        )

    return ambulance_field(found[0], "ambulance_id")


def ask():
    pw = getpass.getpass("password (min 8 characters): ")

    if pw != getpass.getpass("again: "):
        sys.exit("passwords differ")

    return pw


try:
    if args.cmd == "hospitals":
        counts = {}

        for n in db.list_notifications():
            counts[n["hospital_id"]] = (
                counts.get(n["hospital_id"], 0) + 1
            )

        majors = [
            h for h in db.list_hospitals()
            if h.get("is_major")
        ]

        print(
            "Hospitals that can receive notifications "
            "(id, notifications so far, name):"
        )

        for h in sorted(
            majors,
            key=lambda h: (
                -counts.get(h["hospital_id"], 0),
                h["name"]
            )
        ):
            print(
                f"  {h['hospital_id']:<6}"
                f"{counts.get(h['hospital_id'], 0):>4}  "
                f"{h['name']}"
            )

    elif args.cmd == "add":
        hid = hname = aid = None

        if args.role != "admin":
            if not args.hospital:
                sys.exit(
                    f"A {args.role} login needs --hospital."
                )

            hid, hname = resolve_hospital(args.hospital)

        if args.role == "responder":
            if not args.ambulance:
                sys.exit(
                    "A responder login needs --ambulance."
                )

            aid = resolve_ambulance(args.ambulance)

        elif args.ambulance:
            sys.exit("--ambulance can only be used for responder accounts.")

        auth.add_user(
            args.name,
            ask(),
            args.role,
            hid,
            hname,
            ambulance_id=aid
        )

        print(
            f"added {args.name} ({args.role})"
            + (f" at {hname} [{hid}]" if hid else "")
            + (f", ambulance {aid}" if aid else "")
        )

    elif args.cmd == "set-hospital":
        hid, hname = resolve_hospital(args.hospital)

        print(
            f"{args.name} now belongs to {hname} [{hid}]"
            if auth.set_hospital(args.name, hid, hname)
            else "no such user"
        )

    elif args.cmd == "set-ambulance":
        aid = resolve_ambulance(args.ambulance)

        print(
            f"{args.name} is now linked to ambulance {aid}"
            if auth.set_ambulance(args.name, aid)
            else "no such responder user"
        )

    elif args.cmd == "passwd":
        u = auth.load_users().get(args.name.lower())

        if not u:
            sys.exit("no such user")

        auth.add_user(
            args.name,
            ask(),
            u["role"],
            u.get("hospital_id"),
            u.get("hospital"),
            replace=True,
            ambulance_id=u.get("ambulance_id")
        )

        print("password changed")

    elif args.cmd == "remove":
        print(
            "removed"
            if auth.remove_user(args.name)
            else "no such user"
        )

    elif args.cmd == "list":
        for n, u in sorted(auth.load_users().items()):
            where = ""

            if u["role"] != "admin":
                where = (
                    f"{u.get('hospital') or '?'} "
                    f"[{u.get('hospital_id') or 'not linked'}]"
                )

            ambulance = u.get("ambulance_id")

            print(
                f"{n:<20}{u['role']:<12}"
                f"{where:<35}"
                f"{ambulance or ''}"
            )

except ValueError as e:
    sys.exit(str(e))
