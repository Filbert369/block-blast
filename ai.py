"""A heuristic Block Blast player.

The board is stored as one 64-bit number (bit row*8+col), so thousands of moves
can be tried per second. For each tray it searches placements of all three
pieces (a small beam search) and scores the resulting boards with a weighted
sum of features. `train_ai.py` tunes those weights with a genetic algorithm.
"""
import json
import os

from blast import SIZE, Blast

FULL = (1 << 64) - 1
ROW = [0xFF << (8 * i) for i in range(8)]
COL = [sum(1 << (8 * i + j) for i in range(8)) for j in range(8)]
COL0, COL7, ROW0, ROW7 = COL[0], COL[7], ROW[0], ROW[7]

# lines cleared, filled cells, isolated holes, edge roughness, almost-full lines
WEIGHT_NAMES = ["lines", "filled", "isolated", "roughness", "almost"]
DEFAULT_WEIGHTS = [6.0, -0.5, -4.0, -0.35, 1.2]
WEIGHTS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_weights.json")
_cache = {}


def load_weights():
    """Tuned weights from ai_weights.json if it exists, else the defaults."""
    if "w" not in _cache:
        w = list(DEFAULT_WEIGHTS)
        try:
            with open(WEIGHTS_PATH) as f:
                loaded = json.load(f)["weights"]
            if len(loaded) == len(DEFAULT_WEIGHTS):
                w = [float(x) for x in loaded]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        _cache["w"] = w
    return _cache["w"]


def save_weights(weights, **info):
    with open(WEIGHTS_PATH, "w") as f:
        json.dump({"weights": weights, "names": WEIGHT_NAMES, **info}, f, indent=2)
    _cache.pop("w", None)


def to_bits(board):
    bits = 0
    for i in range(SIZE):
        for j in range(SIZE):
            if board[i][j] is not None:
                bits |= 1 << (i * 8 + j)
    return bits


def piece_mask(piece):
    mask = 0
    for dr, dc in piece["cells"]:
        mask |= 1 << (dr * 8 + dc)
    return mask


def features(occ):
    """(filled cells, isolated holes, edge roughness, almost-full lines)."""
    empty = ~occ & FULL
    left = ((occ << 1) & FULL & ~COL0) | COL0     # neighbour on each side, walls count as filled
    right = ((occ >> 1) & ~COL7) | COL7
    up = ((occ << 8) & FULL) | ROW0
    down = (occ >> 8) | ROW7
    three = (left & right & up) | (left & right & down) | (left & up & down) | (right & up & down)
    isolated = (empty & three).bit_count()
    rough = (((occ ^ (occ >> 1)) & ~COL7 & FULL).bit_count()
             + ((occ ^ (occ >> 8)) & (FULL >> 8)).bit_count())
    almost = sum(1 for k in range(8) if (occ & ROW[k]).bit_count() >= 7)
    almost += sum(1 for k in range(8) if (occ & COL[k]).bit_count() >= 7)
    return occ.bit_count(), isolated, rough, almost


def value(occ, w):
    filled, isolated, rough, almost = features(occ)
    return w[1] * filled + w[2] * isolated + w[3] * rough + w[4] * almost


def apply_mask(occ, mask):
    """Place a mask, clear full lines. Returns (new board, lines cleared)."""
    occ |= mask
    clear = 0
    n = 0
    for k in range(8):
        if occ & ROW[k] == ROW[k]:
            clear |= ROW[k]
            n += 1
        if occ & COL[k] == COL[k]:
            clear |= COL[k]
            n += 1
    return occ & ~clear, n


def plan(game, weights=None, beam=4):
    """Best next move as (slot, row, col), or None if nothing can be placed.

    Looks ahead through the whole tray: every order of the remaining pieces,
    keeping the `beam` best partial plans at each step.
    """
    w = weights or load_weights()
    items = [(slot, piece_mask(p), p["h"], p["w"])
             for slot, p in enumerate(game.tray) if p is not None]
    states = [(0.0, to_bits(game.board), (), tuple(range(len(items))))]
    best = None
    for _ in range(len(items)):
        cand = []
        for acc, occ, moves, left in states:
            for idx in left:
                slot, mask, h, wd = items[idx]
                rest = tuple(k for k in left if k != idx)
                for r in range(SIZE - h + 1):
                    for c in range(SIZE - wd + 1):
                        m = mask << (r * 8 + c)
                        if occ & m:
                            continue
                        occ2, n = apply_mask(occ, m)
                        acc2 = acc + w[0] * n * (n + 1) / 2
                        cand.append((acc2 + value(occ2, w), acc2, occ2,
                                     moves + ((slot, r, c),), rest))
        if not cand:
            break
        cand.sort(key=lambda t: -t[0])
        best = cand[0]
        states = [(a, o, mv, rest) for _, a, o, mv, rest in cand[:beam]]
    return best[3][0] if best else None


def play_game(weights=None, seed=None, max_moves=150, beam=1):
    """Let the AI play a whole game with no graphics. Returns (score, moves)."""
    game = Blast(seed=seed)
    moves = 0
    while not game.game_over and moves < max_moves:
        move = plan(game, weights, beam)
        if move is None:
            if game.swaps_left > 0 and game.swap():
                continue
            break
        game.place(*move)
        moves += 1
    return game.score, moves
