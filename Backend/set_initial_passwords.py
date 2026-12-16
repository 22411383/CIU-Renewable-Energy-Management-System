"""
Initialize password hashes for the six demonstration accounts.

Run from the Backend directory after configuring .env and creating the
database with the SQL files:

    python set_initial_passwords.py
"""

from getpass import getpass

from werkzeug.security import generate_password_hash

from app import create_app, db
from app.models import User


ACCOUNT_EMAILS = [
    "admin@ciu.edu",
    "admin2@ciu.edu",
    "technician1@ciu.edu",
    "technician2@ciu.edu",
    "manager1@ciu.edu",
    "manager2@ciu.edu",
]


def main():
    app = create_app()

    with app.app_context():
        users = {
            user.email.lower(): user
            for user in User.query.filter(
                User.email.in_(ACCOUNT_EMAILS)
            ).all()
        }

        missing = [
            email for email in ACCOUNT_EMAILS
            if email not in users
        ]

        if missing:
            print("Password initialization cancelled.")
            print("These accounts were not found in the database:")
            for email in missing:
                print(f" - {email}")
            print("Run Database/inserting_values.sql first.")
            return

        print("Set a new password for each demonstration account.")
        print("Passwords must contain at least 8 characters.")
        print("Input is hidden while typing.\n")

        new_hashes = {}

        for email in ACCOUNT_EMAILS:
            while True:
                password = getpass(f"New password for {email}: ")
                confirmation = getpass("Confirm password: ")

                if len(password) < 8:
                    print("Password must contain at least 8 characters.\n")
                    continue

                if password != confirmation:
                    print("Passwords do not match. Try again.\n")
                    continue

                new_hashes[email] = generate_password_hash(password)
                break

        confirmation = input(
            "\nUpdate password hashes for all six accounts? Type YES: "
        ).strip()

        if confirmation != "YES":
            print("No database changes were made.")
            return

        try:
            for email, password_hash in new_hashes.items():
                users[email].password_hash = password_hash

            db.session.commit()
            print("\nPassword hashes updated successfully.")
            print("Keep the passwords secure; they cannot be recovered from the hashes.")
        except Exception:
            db.session.rollback()
            raise


if __name__ == "__main__":
    main()
