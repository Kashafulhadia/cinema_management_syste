"""
Cinema Management System (CINEORA)
==================================
Course  : Object Oriented Programming
Language: Python 3.8 or newer (only built-in libraries are used)

    python main.py            interactive menu
    python main.py --demo     automatic demo
    python main.py --test     run the self tests

OOP_MAP.md shows where each OOP concept is used.
"""

import os
import sys

from config import DATA_FILE
from helpers import ask_yes_no
from services.cinema import Cinema
from services.demo_data import run_demo
from tests.test_cinema import run_tests
from ui.console_ui import ConsoleUI


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if "--test" in args:
        return 0 if run_tests() else 1
    if "--demo" in args:
        run_demo()
        return 0

    cinema = Cinema("CINEORA")
    ui = ConsoleUI(cinema)
    try:
        if ui.store.exists() and ask_yes_no(f"Saved data found in '{DATA_FILE}'. Load it?"):
            ui.guard(ui.load_data)
        ui.run()
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye!")
    return 0


if __name__ == "__main__":
    # The data folder is found next to this file, from wherever the program is started.
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    sys.exit(main())
