"""
Create the administrator password hash.

Run this once from the backend folder:
    python scripts/create_admin_hash.py

It asks for a password (typed hidden) and prints a hash. Paste the printed
line into backend/.env. The plain password is never stored anywhere.
"""
import getpass
import sys

from werkzeug.security import generate_password_hash


def main():
    password = getpass.getpass("New admin password (min 12 characters): ")
    confirm = getpass.getpass("Repeat password: ")
    if password != confirm:
        print("Passwords do not match.", file=sys.stderr)
        return 1
    if len(password) < 12:
        print("Use at least 12 characters.", file=sys.stderr)
        return 1

    password_hash = generate_password_hash(password)
    print("\nAdd this line to backend/.env (keep the single quotes):\n")
    print(f"ADMIN_PASSWORD_HASH='{password_hash}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
