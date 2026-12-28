"""Block Blast puzzle logic. No pygame in here, so tests and bots can drive it.

You get three pieces at a time and place them anywhere on an 8x8 board. There
is no gravity and no rotation. Complete a full row or column and it clears.
Clearing on consecutive moves builds a combo multiplier.

Extras: undo, swap and bomb power-ups, difficulty levels, a zen mode with no
game over, and quest levels where you collect gems hidden in the blocks.
"""
import copy
import random

SIZE = 8
MAX_SWAPS = 3
MAX_BOMBS = 2

SHAPES = [
    ["X"],
    ["XX"], ["X", "X"],
    ["XXX"], ["X", "X", "X"],
    ["XXXX"], ["X", "X", "X", "X"],
    ["XXXXX"], ["X", "X", "X", "X", "X"],
    ["XX", "XX"],
    ["XXX", "XXX", "XXX"],
    ["XXX", "XXX"], ["XX", "XX", "XX"],
    ["X.", "XX"], [".X", "XX"], ["XX", "X."], ["XX", ".X"],
    ["X..", "X..", "XXX"], ["..X", "..X", "XXX"],
    ["XXX", "X..", "X.."], ["XXX", "..X", "..X"],
    ["XXX", ".X."], [".X.", "XXX"], ["X.", "XX", "X."], [".X", "XX", ".X"],
    [".XX", "XX."], ["XX.", ".XX"], ["X.", "XX", ".X"], [".X", "XX", "X."],
]
NUM_COLORS = 7

# ramp: how many trays it takes for pieces to reach full difficulty.
# need_low / need_high: how many pieces in a tray must be placeable when the
# board is less / more than half full (only when mercy is on).
DIFFICULTIES = {
    "easy":   {"ramp": 50, "need_low": 2, "need_high": 2, "undos": 3, "swaps": 2},
    "normal": {"ramp": 25, "need_low": 1, "need_high": 2, "undos": 2, "swaps": 1},
    "hard":   {"ramp": 12, "need_low": 0, "need_high": 1, "undos": 1, "swaps": 0},
}


def _piece(rows, color):
    cells = [(r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch == "X"]
    return {"cells": cells, "color": color, "h": len(rows), "w": len(rows[0])}


def _shape_class(rows):
    n = sum(row.count("X") for row in rows)
    return "easy" if n <= 3 else "medium" if n == 4 else "hard"


SHAPE_CLASS = [_shape_class(s) for s in SHAPES]


class Blast:
    def __init__(self, seed=None, mercy=True, difficulty="normal", zen=False, level=0):
        """mercy=True deals trays that can actually be played on a crowded board.

        The daily challenge uses mercy=False so everyone gets the same pieces.
        zen=True never ends and has unlimited power-ups. level>0 is quest mode.
        """
        cfg = DIFFICULTIES[difficulty]
        self.rng = random.Random(seed)
        self.mercy = mercy
        self.difficulty = difficulty
        self.zen = zen
        self.board = [[None] * SIZE for _ in range(SIZE)]
        self.score = 0
        self.combo = 0
        self.since_clear = 0
        self.game_over = False
        self.dealt = 0            # trays dealt so far; pieces get harder as it grows
        self.swaps_left = cfg["swaps"]
        self.undos_left = cfg["undos"]
        self.bombs_left = 0
        self.history = None       # snapshot taken before the last move
        self.stats = {"moves": 0, "lines": 0, "best_combo": 0, "biggest": 0, "gems": 0}
        self.level = 0
        self.gems = set()
        self.gems_total = 0
        self.gems_left = 0
        self.level_done = False
        if level:
            self._setup_level(level)
        self.tray = []
        self._new_tray()

    # ---- quest levels ----
    def _setup_level(self, level):
        self.level = level
        self.level_done = False
        self.board = [[None] * SIZE for _ in range(SIZE)]
        cells = [(i, j) for i in range(SIZE) for j in range(SIZE)]
        for i, j in self.rng.sample(cells, min(10 + 2 * level, 28)):
            self.board[i][j] = self.rng.randrange(NUM_COLORS)
        for k in range(SIZE):  # never start with a complete row or column
            if all(self.board[k][j] is not None for j in range(SIZE)):
                self.board[k][self.rng.randrange(SIZE)] = None
            if all(self.board[i][k] is not None for i in range(SIZE)):
                self.board[self.rng.randrange(SIZE)][k] = None
        filled = [(i, j) for i, j in cells if self.board[i][j] is not None]
        n = min(2 + level, 8, len(filled))
        self.gems = set(self.rng.sample(filled, n))
        self.gems_total = self.gems_left = n

    def next_level(self):
        """Start the next quest level after finishing one."""
        if not self.level_done:
            return False
        self._setup_level(self.level + 1)
        self.combo = self.since_clear = 0
        self.history = None
        self.swaps_left = min(MAX_SWAPS, self.swaps_left + 1)
        self._new_tray()
        return True

    def _collect_gems(self, cleared_cells):
        """Collect gems on cleared cells. Returns (count, points, cells)."""
        got = self.gems & set(cleared_cells)
        if not got:
            return 0, 0, set()
        self.gems -= got
        self.gems_left -= len(got)
        self.stats["gems"] += len(got)
        points = 50 * len(got)
        if self.gems_left <= 0:
            self.level_done = True
            points += 100 * self.level
        return len(got), points, got

    # ---- dealing pieces ----
    def occupancy(self):
        return sum(c is not None for row in self.board for c in row) / (SIZE * SIZE)

    def _random_piece(self):
        t = min(1.0, self.dealt / DIFFICULTIES[self.difficulty]["ramp"])
        weight = {"easy": 3 - 2 * t, "medium": 2.0, "hard": 1 + 2 * t}
        rows = self.rng.choices(SHAPES, weights=[weight[k] for k in SHAPE_CLASS])[0]
        return _piece(rows, self.rng.randrange(NUM_COLORS))

    def _new_tray(self):
        self.dealt += 1
        need = 0
        if self.mercy:
            cfg = DIFFICULTIES[self.difficulty]
            need = cfg["need_low"] if self.occupancy() < 0.5 else cfg["need_high"]
        best, best_fits = None, -1
        for _ in range(200):
            tray = [self._random_piece() for _ in range(3)]
            fits = sum(1 for p in tray if self.fits_anywhere(p))
            if fits >= need:
                self.tray = tray
                return
            if fits > best_fits:
                best, best_fits = tray, fits
        if best_fits == 0 and any(c is None for row in self.board for c in row):
            best = [_piece(["X"], self.rng.randrange(NUM_COLORS)) for _ in range(3)]
        self.tray = best

    def _refresh_if_stuck(self):
        for _ in range(20):
            if not self.stuck():
                break
            self._new_tray()

    # ---- placement rules ----
    def can_place(self, piece, r, c):
        for dr, dc in piece["cells"]:
            rr, cc = r + dr, c + dc
            if not (0 <= rr < SIZE and 0 <= cc < SIZE) or self.board[rr][cc] is not None:
                return False
        return True

    def fits_anywhere(self, piece):
        return any(self.can_place(piece, r, c)
                   for r in range(SIZE - piece["h"] + 1)
                   for c in range(SIZE - piece["w"] + 1))

    def stuck(self):
        """True if none of the pieces in the tray can be placed."""
        return not any(p is not None and self.fits_anywhere(p) for p in self.tray)

    def lines_after(self, piece, r, c):
        """Rows and columns that would be full after placing the piece."""
        filled = {(r + dr, c + dc) for dr, dc in piece["cells"]}

        def full(i, j):
            return self.board[i][j] is not None or (i, j) in filled

        rows = [i for i in range(SIZE) if all(full(i, j) for j in range(SIZE))]
        cols = [j for j in range(SIZE) if all(full(i, j) for i in range(SIZE))]
        return rows, cols

    def place(self, slot, r, c):
        """Place tray piece `slot` with its top-left at row r, column c.

        Returns None if the move is illegal, otherwise a dict describing what happened.
        """
        if self.game_over or self.level_done or not (0 <= slot < len(self.tray)):
            return None
        piece = self.tray[slot]
        if piece is None or not self.can_place(piece, r, c):
            return None

        self.history = self._snapshot()
        rows, cols = self.lines_after(piece, r, c)
        placed = [(r + dr, c + dc) for dr, dc in piece["cells"]]
        for i, j in placed:
            self.board[i][j] = piece["color"]

        to_clear = {(i, j) for i in rows for j in range(SIZE)}
        to_clear |= {(i, j) for j in cols for i in range(SIZE)}
        cleared = {(i, j): self.board[i][j] for (i, j) in to_clear}
        for i, j in to_clear:
            self.board[i][j] = None

        lines = len(rows) + len(cols)
        points = len(piece["cells"])
        all_clear = swap_earned = bomb_earned = False
        if lines:
            self.combo += 1
            self.since_clear = 0
            points += 5 * lines * (lines + 1) * self.combo
            if all(cell is None for row in self.board for cell in row):
                all_clear = True
                points += 100
            if (all_clear or self.combo % 4 == 0) and self.swaps_left < MAX_SWAPS:
                self.swaps_left += 1
                swap_earned = True
            if (lines >= 3 or self.combo % 6 == 0) and self.bombs_left < MAX_BOMBS:
                self.bombs_left += 1
                bomb_earned = True
        else:
            self.since_clear += 1
            if self.since_clear >= 3:
                self.combo = 0
        gems, gem_points, gem_cells = self._collect_gems(cleared)
        points += gem_points
        self.score += points

        s = self.stats
        s["moves"] += 1
        s["lines"] += lines
        s["best_combo"] = max(s["best_combo"], self.combo)
        s["biggest"] = max(s["biggest"], lines)

        self.tray[slot] = None
        if all(p is None for p in self.tray):
            self._new_tray()
        if self.level_done:
            pass
        elif self.zen:
            self._refresh_if_stuck()
        else:
            self.game_over = self.stuck() and self.swaps_left == 0

        return {"cleared": cleared, "placed": placed, "lines": lines, "points": points,
                "combo": self.combo, "all_clear": all_clear, "swap_earned": swap_earned,
                "bomb_earned": bomb_earned, "gems": gems, "gem_cells": gem_cells,
                "level_complete": self.level_done}

    # ---- power-ups ----
    def swap(self):
        """Spend a swap charge to deal a brand new tray (free in zen mode)."""
        if self.game_over or self.level_done:
            return False
        if not self.zen:
            if self.swaps_left <= 0:
                return False
            self.swaps_left -= 1
        self.history = None
        self._new_tray()
        if self.zen:
            self._refresh_if_stuck()
        else:
            self.game_over = self.stuck() and self.swaps_left == 0
        return True

    def bomb(self, r, c):
        """Blast the 3x3 area around (r, c). Returns None if it can't be used."""
        if self.game_over or self.level_done or not (0 <= r < SIZE and 0 <= c < SIZE):
            return None
        if not self.zen and self.bombs_left <= 0:
            return None
        cells = {(i, j) for i in range(max(0, r - 1), min(SIZE, r + 2))
                 for j in range(max(0, c - 1), min(SIZE, c + 2))
                 if self.board[i][j] is not None}
        if not cells:
            return None
        self.history = self._snapshot()
        if not self.zen:
            self.bombs_left -= 1
        cleared = {(i, j): self.board[i][j] for (i, j) in cells}
        for i, j in cells:
            self.board[i][j] = None
        gems, gem_points, gem_cells = self._collect_gems(cleared)
        points = 3 * len(cells) + gem_points
        self.score += points
        return {"cleared": cleared, "points": points, "gems": gems, "gem_cells": gem_cells,
                "level_complete": self.level_done}

    # ---- undo ----
    def _snapshot(self):
        return {
            "board": [row[:] for row in self.board],
            "tray": copy.deepcopy(self.tray),
            "score": self.score, "combo": self.combo, "since_clear": self.since_clear,
            "game_over": self.game_over, "dealt": self.dealt,
            "swaps_left": self.swaps_left, "bombs_left": self.bombs_left,
            "stats": dict(self.stats), "rng": self.rng.getstate(),
            "gems": set(self.gems), "gems_left": self.gems_left,
            "level_done": self.level_done,
        }

    def undo(self):
        """Take back the last move (works once per move, limited charges)."""
        if self.history is None or (not self.zen and self.undos_left <= 0):
            return False
        s = self.history
        self.board, self.tray = s["board"], s["tray"]
        self.score, self.combo, self.since_clear = s["score"], s["combo"], s["since_clear"]
        self.game_over, self.dealt = s["game_over"], s["dealt"]
        self.swaps_left, self.bombs_left = s["swaps_left"], s["bombs_left"]
        self.stats = s["stats"]
        self.rng.setstate(s["rng"])
        self.gems, self.gems_left, self.level_done = s["gems"], s["gems_left"], s["level_done"]
        self.history = None
        if not self.zen:
            self.undos_left -= 1
        return True

    # ---- saving a game in progress ----
    def to_dict(self):
        """Everything needed to resume this game, as plain JSON-friendly data."""
        state = self.rng.getstate()
        return {
            "v": 1, "mercy": self.mercy, "difficulty": self.difficulty, "zen": self.zen,
            "board": self.board, "tray": self.tray, "score": self.score,
            "combo": self.combo, "since_clear": self.since_clear,
            "game_over": self.game_over, "dealt": self.dealt,
            "swaps_left": self.swaps_left, "undos_left": self.undos_left,
            "bombs_left": self.bombs_left, "stats": self.stats,
            "level": self.level, "gems": sorted(self.gems), "gems_total": self.gems_total,
            "gems_left": self.gems_left, "level_done": self.level_done,
            "rng": [state[0], list(state[1]), state[2]],
        }

    @classmethod
    def from_dict(cls, d):
        g = cls.__new__(cls)
        g.rng = random.Random()
        r = d["rng"]
        g.rng.setstate((r[0], tuple(r[1]), r[2]))
        g.mercy, g.zen = bool(d["mercy"]), bool(d["zen"])
        g.difficulty = d["difficulty"]
        if g.difficulty not in DIFFICULTIES:
            raise ValueError("bad difficulty")
        g.board = [list(row) for row in d["board"]]
        if len(g.board) != SIZE or any(len(row) != SIZE for row in g.board):
            raise ValueError("bad board")
        g.tray = [None if p is None else
                  {"cells": [tuple(x) for x in p["cells"]], "color": p["color"],
                   "h": p["h"], "w": p["w"]} for p in d["tray"]]
        if len(g.tray) != 3:
            raise ValueError("bad tray")
        for name in ("score", "combo", "since_clear", "game_over", "dealt", "swaps_left",
                     "undos_left", "bombs_left", "level", "gems_total", "gems_left",
                     "level_done"):
            setattr(g, name, d[name])
        g.stats = dict(d["stats"])
        g.gems = {tuple(x) for x in d["gems"]}
        g.history = None
        return g
