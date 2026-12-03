import json
import base64
import urllib.request
import urllib.error
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000"
USERS_FILE = Path("data/users.json")

def test_account(username, password, expected_role,
                 expected_hospital=None, expected_ambulance=None):
    credentials = base64.b64encode(
        f"{username}:{password}".encode()
    ).decode()

    request = urllib.request.Request(
        f"{BASE_URL}/auth/me",
        headers={"Authorization": f"Basic {credentials}"}
    )

    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            data = json.loads(response.read().decode())

        passed = data.get("role") == expected_role

        if expected_hospital is not None:
            passed &= data.get("hospital_id") == expected_hospital

        if expected_ambulance is not None:
            passed &= data.get("ambulance_id") == expected_ambulance

        print(
            f"[{'PASS' if passed else 'FAIL'}] {username}: "
            f"role={data.get('role')}, "
            f"hospital={data.get('hospital_id')}, "
            f"ambulance={data.get('ambulance_id')}"
        )
        return bool(passed)

    except Exception as error:
        print(f"[FAIL] {username}: {error}")
        return False


def main():
    with USERS_FILE.open() as file:
        users = json.load(file)

    passed = failed = 0

    for username, user in users.items():
        role = user.get("role")

        if role == "hospital":
            password = "12345678"
        elif role == "responder" and username.startswith("responder_h"):
            password = "12345678"
        else:
            continue

        result = test_account(
            username,
            password,
            role,
            user.get("hospital_id"),
            user.get("ambulance_id")
        )

        if result:
            passed += 1
        else:
            failed += 1

    print("\n========== SUMMARY ==========")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Total:  {passed + failed}")


if __name__ == "__main__":
    main()
