# FILE HANDLING: saving and loading.
# OOP concept : CLASS and OBJECT
# Where       : DataStore.save() and DataStore.load()
# Why         : the data is still there after the program closes
# UI path     : Main Menu > Save data to file

import json
import os
import tempfile

from config import DATA_FILE
from errors import CinemaError, NotFoundError
from services.cinema import Cinema


# [R8: FILE HANDLING] Keeps all the cinema data in one JSON file.
class DataStore:
    """Keeps the cinema data in a JSON file."""

    def __init__(self, path=DATA_FILE):
        self.path = path

    def exists(self):
        return os.path.exists(self.path)

    # [R8: FILE HANDLING] Writes a temporary file first, then replaces the old one.
    # UI: Main Menu > Save data to file
    def save(self, cinema):
        folder = os.path.dirname(os.path.abspath(self.path))
        handle, temp_path = tempfile.mkstemp(dir=folder, suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump(cinema.to_dict(), stream, indent=2)
            os.replace(temp_path, self.path)          # the old file is replaced in one step
        except OSError as error:
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise CinemaError(f"Could not save the file: {error}")

    # [R8: FILE HANDLING] Reads the file and builds the Cinema again.
    # UI: Main Menu > Load data from file
    # [R7: EXCEPTION HANDLING] A missing or damaged file gives a clear error.
    def load(self, clock=None):
        if not self.exists():
            raise NotFoundError(f"The file '{self.path}' was not found.")
        try:
            with open(self.path, "r", encoding="utf-8") as stream:
                data = json.load(stream)
            return Cinema.from_dict(data, clock)
        except (ValueError, KeyError, TypeError):
            raise CinemaError("The data file is damaged and could not be read.")
