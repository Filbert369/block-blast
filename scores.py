"""Best scores, stats, settings and saved games, kept in highscores.json."""
import json
import os

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscores.json")
STAT_KEYS = ("games", "moves", "lines", "score", "best_combo", "gems")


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
        old = data.get("blast", 0)  # the very first version stored one Block Blast score
        best = {"classic-normal": old if isinstance(old, int) else 0}
    out = {"best": best}
    for name in ("settings", "stats", "saves"):
        out[name] = data.get(name) if isinstance(data.get(name), dict) else {}
    return out


def _save(data):
    try:
        with open(PATH, "w") as f:
            json.dump(data, f)
    except OSError:
        pass


# ---- best scores ----
def _best_of(data, key):
    value = data["best"].get(key)
    if value is None and key == "classic-normal":
        value = data["best"].get("classic", 0)  # the score from the previous version
    return int(value or 0)


def best(key):
    return _best_of(_load(), key)


def submit(key, score):
    """Save the score if it beats the old best. Returns the best score."""
    data = _load()
    if score > _best_of(data, key):
        data["best"][key] = score
        _save(data)
    return _best_of(data, key)


# ---- settings ----
def setting(name, default):
    return _load()["settings"].get(name, default)


def set_setting(name, value):
    data = _load()
    data["settings"][name] = value
    _save(data)


# ---- lifetime stats ----
def stats():
    saved = _load()["stats"]
    return {k: int(saved.get(k, 0)) for k in STAT_KEYS}


def add_stats(game_stats, score):
    """Add one finished game to the lifetime totals."""
    data = _load()
    s = data["stats"]
    s["games"] = int(s.get("games", 0)) + 1
    s["score"] = int(s.get("score", 0)) + int(score)
    for k in ("moves", "lines", "gems"):
        s[k] = int(s.get(k, 0)) + int(game_stats.get(k, 0))
    s["best_combo"] = max(int(s.get("best_combo", 0)), int(game_stats.get("best_combo", 0)))
    _save(data)


# ---- saved games in progress ----
def save_game(key, payload):
    data = _load()
    data["saves"][key] = payload
    _save(data)


def load_game(key):
    return _load()["saves"].get(key)


def clear_game(key):
    data = _load()
    if key in data["saves"]:
        del data["saves"][key]
        _save(data)
