"""Block Blast puzzle logic. No pygame in here, so tests and bots can drive it.

You get three pieces at a time and place them anywhere on an 8x8 board. There
is no gravity and no rotation. Complete a full row or column and it clears.
Clearing on consecutive moves builds a combo multiplier.
"""
import copy
import random

SIZE = 8
MAX_SWAPS = 3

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


def _piece(rows, color):
    cells = [(r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch == "X"]
    return {"cells": cells, "color": color, "h": len(rows), "w": len(rows[0])}


def _difficulty(rows):
    n = sum(row.count("X") for row in rows)
    return "easy" if n <= 3 else "medium" if n == 4 else "hard"


DIFFICULTY = [_difficulty(s) for s in SHAPES]


class Blast:
    def __init__(self, seed=None, mercy=True):
        """mercy=True deals trays that can actually be played on a crowded board.

        The daily challenge uses mercy=False so everyone gets the same pieces.
        """
        self.rng = random.Random(seed)
        self.mercy = mercy
        self.board = [[None] * SIZE for _ in range(SIZE)]
        self.score = 0
        self.combo = 0
        self.since_clear = 0
        self.game_over = False
        self.dealt = 0            # trays dealt so far; pieces get harder as it grows
        self.swaps_left = 1
        self.undos_left = 2
        self.history = None       # snapshot taken before the last move
        self.stats = {"moves": 0, "lines": 0, "best_combo": 0, "biggest": 0}
        self.tray = []
        self._new_tray()

    # ---- dealing pieces ----
    def occupancy(self):
        return sum(c is not None for row in self.board for c in row) / (SIZE * SIZE)

    def _random_piece(self):
        t = min(1.0, self.dealt / 25)
        weight = {"easy": 3 - 2 * t, "medium": 2.0, "hard": 1 + 2 * t}
        rows = self.rng.choices(SHAPES, weights=[weight[d] for d in DIFFICULTY])[0]
        return _piece(rows, self.rng.randrange(NUM_COLORS))

    def _new_tray(self):
        self.dealt += 1
        need = 0
        if self.mercy:
            need = 1 if self.occupancy() < 0.5 else 2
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
        if self.game_over or not (0 <= slot < len(self.tray)):
            return None
        piece = self.tray[slot]
        if piece is None or not self.can_place(piece, r, c):
            return None

        self.history = self._snapshot()
        rows, cols = self.lines_after(piece, r, c)
        for dr, dc in piece["cells"]:
            self.board[r + dr][c + dc] = piece["color"]

        to_clear = {(i, j) for i in rows for j in range(SIZE)}
        to_clear |= {(i, j) for j in cols for i in range(SIZE)}
        cleared = {(i, j): self.board[i][j] for (i, j) in to_clear}
        for i, j in to_clear:
            self.board[i][j] = None

        lines = len(rows) + len(cols)
        points = len(piece["cells"])
        all_clear = False
        swap_earned = False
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
        else:
            self.since_clear += 1
            if self.since_clear >= 3:
                self.combo = 0
        self.score += points

        s = self.stats
        s["moves"] += 1
        s["lines"] += lines
        s["best_combo"] = max(s["best_combo"], self.combo)
        s["biggest"] = max(s["biggest"], lines)

        self.tray[slot] = None
        if all(p is None for p in self.tray):
            self._new_tray()
        self.game_over = self.stuck() and self.swaps_left == 0

        return {"cleared": cleared, "lines": lines, "points": points,
                "combo": self.combo, "all_clear": all_clear, "swap_earned": swap_earned}

    # ---- power-ups ----
    def swap(self):
        """Spend a swap charge to deal a brand new tray."""
        if self.game_over or self.swaps_left <= 0:
            return False
        self.swaps_left -= 1
        self.history = None
        self._new_tray()
        self.game_over = self.stuck() and self.swaps_left == 0
        return True

    def _snapshot(self):
        return {
            "board": [row[:] for row in self.board],
            "tray": copy.deepcopy(self.tray),
            "score": self.score, "combo": self.combo, "since_clear": self.since_clear,
            "game_over": self.game_over, "dealt": self.dealt, "swaps_left": self.swaps_left,
            "stats": dict(self.stats), "rng": self.rng.getstate(),
        }

    def undo(self):
        """Take back the last move (works once per move, limited charges)."""
        if self.history is None or self.undos_left <= 0:
            return False
        s = self.history
        self.board, self.tray = s["board"], s["tray"]
        self.score, self.combo, self.since_clear = s["score"], s["combo"], s["since_clear"]
        self.game_over, self.dealt, self.swaps_left = s["game_over"], s["dealt"], s["swaps_left"]
        self.stats = s["stats"]
        self.rng.setstate(s["rng"])
        self.history = None
        self.undos_left -= 1
        return True
