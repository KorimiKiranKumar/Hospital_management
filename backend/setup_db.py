"""
Helper script to initialize the MySQL 8 database (`hospital_management_db`),
verify connectivity using credentials from `backend/.env`, run migrations, and seed data.

Usage (from backend/ folder):
    python setup_db.py
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DB_NAME = os.getenv("DB_NAME", "hospital_management_db").strip()
DB_USER = os.getenv("DB_USER", "root").strip()
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_HOST = os.getenv("DB_HOST", "127.0.0.1").strip()
DB_PORT = int(os.getenv("DB_PORT", "3306").strip() or 3306)


def main():
    if not (BASE_DIR / ".env").exists():
        print("ERROR: backend/.env file not found. Copy backend/.env.example to backend/.env first.")
        sys.exit(1)

    if not DB_PASSWORD:
        print(
            "ERROR: DB_PASSWORD is empty in backend/.env.\n"
            "Open backend/.env and set your MySQL 8 password for DB_USER="
            f"'{DB_USER}', then re-run: python setup_db.py"
        )
        sys.exit(1)

    try:
        import MySQLdb
        conn = MySQLdb.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            passwd=DB_PASSWORD,
            charset="utf8mb4",
            connect_timeout=10,
        )
        cur = conn.cursor()
        cur.execute(
            f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        cur.execute("SELECT VERSION()")
        version = cur.fetchone()[0]
        cur.close()
        conn.close()
        print(f"OK: Connected to MySQL {version} and ensured database '{DB_NAME}' exists (utf8mb4).")
    except Exception as exc:
        print(
            f"ERROR: Could not connect to MySQL at {DB_HOST}:{DB_PORT} as '{DB_USER}'.\n"
            f"Details: {exc}\n"
            "Check DB_HOST, DB_PORT, DB_USER, and DB_PASSWORD in backend/.env."
        )
        sys.exit(1)

    # Run Django migrate and seed_hospital
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.core.management import execute_from_command_line

    print("\nRunning migrations...")
    execute_from_command_line(["manage.py", "migrate"])

    print("\nSeeding hospital info, Cardiology & Physiotherapy specialities, and default doctors...")
    execute_from_command_line(["manage.py", "seed_hospital"])

    print("\nDone! Next steps:")
    print("  1. Create an admin account: python manage.py createsuperuser")
    print("  2. Run the test suite:      python manage.py test")
    print("  3. Start the server:        python manage.py runserver")


if __name__ == "__main__":
    main()
