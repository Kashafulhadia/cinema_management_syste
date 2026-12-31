"""Start the cinema application: python main.py"""
import sqlite3
import sys

from cinema.config import DATABASE_PATH
from cinema.database import Database
from cinema.seed import prepare_sample_data
from cinema.services import Services


def main() -> int:
    try:
        from cinema.ui.app import CinemaApp
    except ModuleNotFoundError as error:
        print(f"Missing library: {error.name}. Run: python -m pip install -r requirements.txt")
        return 1
    try:
        db = Database(DATABASE_PATH)
    except sqlite3.Error as error:
        print(f"The database {DATABASE_PATH} could not be opened: {error}")
        return 1
    try:
        services = Services(db)
        prepare_sample_data(db, services)
        CinemaApp(services).mainloop()
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
