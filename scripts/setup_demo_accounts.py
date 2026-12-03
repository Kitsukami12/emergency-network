import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from app.core import auth

ROOT = Path(__file__).resolve().parents[1]
HOSPITALS_FILE = ROOT / "data/seeds/hospitals_clean.json"
USERS_FILE = auth.USERS_FILE
PASSWORD = "12345678"

# hospital_id, hospital name, ambulance 1, ambulance 2
ASSIGNMENTS = [
    ("H001", "Greater Kailash Hospital", "A01", "A02"),
    ("H026", "Bombay Hospital,Indore", "A03", "A04"),
    ("H016", "Mohak Hitech Speciality Hospital", "A05", "A06"),
    ("H017", "Pushpkunj Hospital", "A07", "A08"),
    ("H025", "Shri Malwa Hospital and Research Center", "A09", "A10"),
    ("H037", "Choithram Hospital and Research Centre", "A11", "A12"),
    ("H002", "Indore Institute Of Medical Scinces", "A13", "A14"),
    ("H015", "St.Francis Hospital And Research Centre", "A15", "A16"),
    ("H032", "Super Speciality Hospital", "A17", "A18"),
    ("H012", "Al Shifa National Hospital and Research Centre", "A19", "A20"),
    ("H027", "Nakshatra Heart and Multispeciality Hospital", "A21", "A22"),
    ("H014", "Aryan Hospital and Research Centre", "A23", "A24"),
    ("H028", "Shri Sai Baba Hospital & Research Centre", "A25", "A26"),
    ("H020", "Lady Halima Hospital And Research Center", "A27", "A28"),
    ("H022", "Devi Ahilya Hospital and Research Centre", "A29", "A30"),
    ("H005", "City Hospital and Research Centre", "A31", "A32"),
    ("H010", "District Hospital,Indore", "A33", "A34"),
    ("H019", "Mediplus Hospital and Research Centre", "A35", "A36"),
    ("H004", "Medanta", "A37", "A38"),
    ("H031", "Vishesh Jupiter Hospital", "A39", "A40"),
    ("H009", "Shakuntala Devi Hospital And Research Centre", "A41", "A42"),
    ("H033", "bombay hospital", "A43", "A44"),
    ("H011", "Bafna Hospital and Orthopaedic Research Centre", "A45", "A46"),
    ("H023", "Ent Hospital and Research Centre", "A47", "A48"),
    ("H029", "Choithram hospital and research center indore", "A49", "A50"),
]


def username_slug(value):
    value = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return value[:22]


def main():
    hospitals = json.loads(HOSPITALS_FILE.read_text())
    hospital_by_id = {h["hospital_id"]: h for h in hospitals}

    # Validate all hospital IDs before changing any accounts.
    for hid, name, a1, a2 in ASSIGNMENTS:
        h = hospital_by_id.get(hid)
        if not h or not h.get("is_major"):
            raise SystemExit(f"Hospital validation failed: {hid} - {name}")
        if h["name"].strip().lower() != name.strip().lower():
            raise SystemExit(
                f"Name mismatch for {hid}: {name!r} vs {h['name']!r}"
            )

    users = auth.load_users()
    if not users:
        raise SystemExit("users.json is empty or could not be read. No changes made.")

    # Keep a backup before modifying users.json.
    backup = USERS_FILE.with_name(
        f"users.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )
    shutil.copy2(USERS_FILE, backup)

    hospital_count = 0
    responder_count = 0

    for hid, name, ambulance1, ambulance2 in ASSIGNMENTS:
        # Reuse an existing hospital login for this hospital, if present.
        existing = sorted(
            username for username, rec in users.items()
            if rec.get("role") == "hospital" and rec.get("hospital_id") == hid
        )

        if existing:
            hospital_username = existing[0]
        elif hid == "H004" and users.get("medanta", {}).get("role") == "hospital":
            hospital_username = "medanta"
        else:
            hospital_username = f"hospital_{hid.lower()}"

        existing_record = users.get(hospital_username)
        if existing_record and existing_record.get("role") != "hospital":
            raise SystemExit(
                f"Username collision: {hospital_username}. No changes saved."
            )

        users[hospital_username] = {
            "role": "hospital",
            "hospital": name,
            "hospital_id": hid,
            "hash": auth.hash_password(PASSWORD),
        }
        hospital_count += 1

        for index, ambulance_id in enumerate((ambulance1, ambulance2), start=1):
            responder_username = f"responder_{hid.lower()}_{index}"
            old = users.get(responder_username)

            if old and old.get("role") != "responder":
                raise SystemExit(
                    f"Username collision: {responder_username}. No changes saved."
                )

            users[responder_username] = {
                "role": "responder",
                "hospital": name,
                "hospital_id": hid,
                "ambulance_id": ambulance_id,
                "hash": auth.hash_password(PASSWORD),
            }
            responder_count += 1

    auth._save(users)

    print("\nDemo accounts created/updated successfully.")
    print(f"Hospitals: {hospital_count}")
    print(f"Responders: {responder_count}")
    print(f"Password for generated accounts: {PASSWORD}")
    print(f"Admin account preserved.")
    print(f"Existing responder accounts preserved.")
    print(f"Backup: {backup}\n")

    print("HOSPITAL LOGIN | RESPONDER 1 | AMBULANCE 1 | RESPONDER 2 | AMBULANCE 2")
    for hid, name, a1, a2 in ASSIGNMENTS:
        hospital_users = sorted(
            username for username, rec in users.items()
            if rec.get("role") == "hospital" and rec.get("hospital_id") == hid
        )
        hospital_user = hospital_users[0]
        print(
            f"{hospital_user:<18} "
            f"responder_{hid.lower()}_1 ({a1}) | "
            f"responder_{hid.lower()}_2 ({a2})"
        )


if __name__ == "__main__":
    main()
