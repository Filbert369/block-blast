"""Best scores and settings, saved next to the game in highscores.json."""
import json
import os

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscores.json")


def _load():
    try:
        with open(PATH) as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError
    except (OSError, ValueError):
        data = {}
    best = data.get("best")
    if not isinstance(best, dict):
        old = data.get("blast", 0)  # older versions stored a single Block Blast score
        best = {"classic": old if isinstance(old, int) else 0}
    settings = data.get("settings")
    return {"best": best, "settings": settings if isinstance(settings, dict) else {}}


def _save(data):
    try:
        with open(PATH, "w") as f:
            json.dump(data, f)
    except OSError:
        pass


def best(key):
    return int(_load()["best"].get(key, 0))


def submit(key, score):
    """Save the score if it beats the old best. Returns the best score."""
    data = _load()
    if score > data["best"].get(key, 0):
        data["best"][key] = score
        _save(data)
    return int(data["best"].get(key, 0))


def setting(name, default):
    return _load()["settings"].get(name, default)


def set_setting(name, value):
    data = _load()
    data["settings"][name] = value
    _save(data)
