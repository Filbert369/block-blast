import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from blast import Blast, SIZE, _piece


def first_move(g):
    for slot, p in enumerate(g.tray):
        if p is None:
            continue
        for r in range(SIZE):
            for c in range(SIZE):
                if g.can_place(p, r, c):
                    return slot, r, c


def singles():
    return [_piece(["X"], 2), _piece(["X"], 2), _piece(["X"], 2)]


def checkerboard(g):
    """Every empty cell is isolated, so a 2-block piece never fits."""
    g.board = [[1 if (i + j) % 2 == 0 else None for j in range(SIZE)] for i in range(SIZE)]
    g.tray = [_piece(["X"], 0), _piece(["XX"], 0), _piece(["XX"], 0)]


class TestBlast(unittest.TestCase):
    def setUp(self):
        self.g = Blast(seed=3)

    def test_tray_has_three_pieces_and_one_fits(self):
        self.assertEqual(len(self.g.tray), 3)
        self.assertTrue(any(self.g.fits_anywhere(p) for p in self.g.tray))

    def test_cannot_place_off_board_or_on_top(self):
        p = _piece(["XX"], 0)
        self.assertFalse(self.g.can_place(p, 0, SIZE - 1))
        self.g.board[0][0] = 1
        self.assertFalse(self.g.can_place(p, 0, 0))
        self.assertTrue(self.g.can_place(p, 1, 0))

    def test_completing_a_row_clears_it_and_scores(self):
        self.g.board[0] = [1] * (SIZE - 1) + [None]
        self.g.tray = singles()
        result = self.g.place(0, 0, SIZE - 1)
        self.assertEqual(result["lines"], 1)
        self.assertTrue(all(c is None for c in self.g.board[0]))
        self.assertEqual(self.g.score, 1 + 5 * 1 * 2 * 1 + 100)  # includes all-clear bonus
        self.assertTrue(result["all_clear"])

    def test_all_clear_earns_a_swap(self):
        self.g.board[0] = [1] * (SIZE - 1) + [None]
        self.g.tray = singles()
        before = self.g.swaps_left
        result = self.g.place(0, 0, SIZE - 1)
        self.assertTrue(result["swap_earned"])
        self.assertEqual(self.g.swaps_left, before + 1)

    def test_row_and_column_clear_together(self):
        for j in range(SIZE - 1):
            self.g.board[0][j] = 1
        for i in range(1, SIZE):
            self.g.board[i][SIZE - 1] = 1
        self.g.board[7][0] = 4  # stray block so it isn't an all-clear
        self.g.tray = singles()
        result = self.g.place(0, 0, SIZE - 1)
        self.assertEqual(result["lines"], 2)

    def test_combo_builds_and_resets(self):
        self.g.tray = singles()
        self.g.board[0] = [1] * (SIZE - 1) + [None]
        self.g.board[7][0] = 4
        self.g.place(0, 0, SIZE - 1)
        self.assertEqual(self.g.combo, 1)
        for k in range(3):
            self.g.tray = singles()
            self.g.place(0, 3 + k, 3)
        self.assertEqual(self.g.combo, 0)

    def test_stats_are_tracked(self):
        self.g.board[0] = [1] * (SIZE - 1) + [None]
        self.g.board[7][0] = 4
        self.g.tray = singles()
        self.g.place(0, 0, SIZE - 1)
        st = self.g.stats
        self.assertEqual((st["moves"], st["lines"], st["best_combo"], st["biggest"]),
                         (1, 1, 1, 1))

    def test_game_over_when_nothing_fits_and_no_swaps(self):
        checkerboard(self.g)
        self.g.swaps_left = 0
        self.g.place(0, 0, 1)
        self.assertTrue(self.g.game_over)

    def test_a_swap_charge_keeps_you_alive(self):
        checkerboard(self.g)
        self.g.swaps_left = 1
        self.g.place(0, 0, 1)
        self.assertFalse(self.g.game_over)
        self.assertTrue(self.g.stuck())
        self.assertTrue(self.g.swap())
        self.assertFalse(self.g.stuck())
        self.assertFalse(self.g.game_over)

    def test_swap_costs_a_charge_and_deals_a_full_tray(self):
        self.g.swaps_left = 1
        self.assertTrue(self.g.swap())
        self.assertEqual(self.g.swaps_left, 0)
        self.assertTrue(all(p is not None for p in self.g.tray))
        self.assertFalse(self.g.swap())

    def test_undo_restores_the_previous_state(self):
        g = Blast(seed=5)
        board_before = [row[:] for row in g.board]
        tray_before = [p["cells"] for p in g.tray]
        slot, r, c = first_move(g)
        g.place(slot, r, c)
        self.assertGreater(g.score, 0)
        self.assertTrue(g.undo())
        self.assertEqual(g.board, board_before)
        self.assertEqual([p["cells"] for p in g.tray], tray_before)
        self.assertEqual((g.score, g.undos_left), (0, 1))
        self.assertFalse(g.undo())  # only one step back per move

    def test_undo_can_rescue_a_finished_game(self):
        checkerboard(self.g)
        self.g.swaps_left = 0
        self.g.place(0, 0, 1)
        self.assertTrue(self.g.game_over)
        self.assertTrue(self.g.undo())
        self.assertFalse(self.g.game_over)

    def test_daily_pieces_are_the_same_for_everyone(self):
        a, b = Blast(seed=7, mercy=False), Blast(seed=7, mercy=False)
        self.assertEqual([(p["cells"], p["color"]) for p in a.tray],
                         [(p["cells"], p["color"]) for p in b.tray])

    def test_pieces_get_harder_over_time(self):
        def hard_share(dealt):
            g = Blast(seed=1)
            g.dealt = dealt
            pieces = [g._random_piece() for _ in range(600)]
            return sum(len(p["cells"]) >= 5 for p in pieces) / len(pieces)
        self.assertGreater(hard_share(100), hard_share(0))


class TestDifficulty(unittest.TestCase):
    def test_charges_depend_on_difficulty(self):
        easy, normal, hard = (Blast(seed=1, difficulty=d) for d in ("easy", "normal", "hard"))
        self.assertEqual((easy.undos_left, easy.swaps_left), (3, 2))
        self.assertEqual((normal.undos_left, normal.swaps_left), (2, 1))
        self.assertEqual((hard.undos_left, hard.swaps_left), (1, 0))

    def test_hard_ramps_up_faster(self):
        def hard_share(difficulty):
            g = Blast(seed=1, difficulty=difficulty)
            g.dealt = 12
            pieces = [g._random_piece() for _ in range(800)]
            return sum(len(p["cells"]) >= 5 for p in pieces) / len(pieces)
        self.assertGreater(hard_share("hard"), hard_share("easy"))


class TestBomb(unittest.TestCase):
    def setUp(self):
        self.g = Blast(seed=2)
        for i in range(2, 5):
            for j in range(2, 5):
                self.g.board[i][j] = 1

    def test_bomb_needs_a_charge(self):
        self.g.bombs_left = 0
        self.assertIsNone(self.g.bomb(3, 3))

    def test_bomb_clears_a_3x3_area_and_scores(self):
        self.g.bombs_left = 1
        result = self.g.bomb(3, 3)
        self.assertEqual(len(result["cleared"]), 9)
        self.assertEqual(self.g.bombs_left, 0)
        self.assertEqual(self.g.score, 27)
        self.assertTrue(all(self.g.board[i][j] is None for i in range(SIZE) for j in range(SIZE)))

    def test_bomb_on_empty_space_is_refused(self):
        self.g.bombs_left = 1
        self.assertIsNone(self.g.bomb(7, 7))
        self.assertEqual(self.g.bombs_left, 1)

    def test_bomb_can_be_undone(self):
        self.g.bombs_left = 1
        self.g.bomb(3, 3)
        self.assertTrue(self.g.undo())
        self.assertEqual(self.g.bombs_left, 1)
        self.assertIsNotNone(self.g.board[3][3])

    def test_clearing_three_lines_earns_a_bomb(self):
        g = Blast(seed=4)
        for i in range(3):
            g.board[i] = [1] * (SIZE - 1) + [None]
        g.board[7][0] = 4  # not an all-clear
        g.tray = [_piece(["X", "X", "X"], 2), _piece(["X"], 2), _piece(["X"], 2)]
        result = g.place(0, 0, SIZE - 1)
        self.assertEqual(result["lines"], 3)
        self.assertTrue(result["bomb_earned"])
        self.assertEqual(g.bombs_left, 1)


class TestZen(unittest.TestCase):
    def test_zen_never_ends_and_deals_fresh_pieces(self):
        g = Blast(seed=1, zen=True)
        checkerboard(g)
        g.swaps_left = 0
        g.place(0, 0, 1)
        self.assertFalse(g.game_over)
        self.assertFalse(g.stuck())

    def test_zen_power_ups_are_unlimited(self):
        g = Blast(seed=1, zen=True)
        g.swaps_left = g.undos_left = g.bombs_left = 0
        self.assertTrue(g.swap())
        g.board[3][3] = 1
        self.assertIsNotNone(g.bomb(3, 3))
        self.assertTrue(g.undo())


class TestQuest(unittest.TestCase):
    def test_level_starts_with_blocks_and_gems(self):
        g = Blast(seed=3, level=1)
        filled = sum(c is not None for row in g.board for c in row)
        self.assertGreater(filled, 0)
        self.assertEqual(g.gems_total, len(g.gems))
        self.assertTrue(all(g.board[i][j] is not None for i, j in g.gems))
        for k in range(SIZE):  # never starts with a finished line
            self.assertTrue(any(c is None for c in g.board[k]))

    def test_clearing_a_gem_collects_it_and_finishes_the_level(self):
        g = Blast(seed=3, level=1)
        g.board = [[None] * SIZE for _ in range(SIZE)]
        g.board[0] = [1] * (SIZE - 1) + [None]
        g.board[7][0] = 4
        g.gems, g.gems_total, g.gems_left = {(0, 0)}, 1, 1
        g.tray = singles()
        result = g.place(0, 0, SIZE - 1)
        self.assertEqual(result["gems"], 1)
        self.assertTrue(result["level_complete"])
        self.assertTrue(g.level_done)
        self.assertEqual(result["points"], 1 + 10 + 50 + 100)
        self.assertIsNone(g.place(1, 3, 3))  # waiting for the next level

    def test_next_level_is_bigger(self):
        g = Blast(seed=3, level=1)
        g.level_done = True
        self.assertTrue(g.next_level())
        self.assertEqual(g.level, 2)
        self.assertFalse(g.level_done)
        self.assertGreaterEqual(g.gems_total, 4)
        self.assertFalse(Blast(seed=3, level=1).next_level())  # level not finished

    def test_undo_brings_a_gem_back(self):
        g = Blast(seed=3, level=1)
        g.board = [[None] * SIZE for _ in range(SIZE)]
        g.board[0] = [1] * (SIZE - 1) + [None]
        g.board[7][0] = 4
        g.gems, g.gems_total, g.gems_left = {(0, 0), (7, 0)}, 2, 2
        g.tray = singles()
        g.place(0, 0, SIZE - 1)
        self.assertEqual(g.gems_left, 1)
        g.undo()
        self.assertEqual((g.gems_left, g.gems), (2, {(0, 0), (7, 0)}))


class TestSaveLoad(unittest.TestCase):
    def roundtrip(self, g):
        return Blast.from_dict(json.loads(json.dumps(g.to_dict())))

    def test_a_saved_game_resumes_exactly(self):
        a = Blast(seed=4)
        a.place(*first_move(a))
        b = self.roundtrip(a)
        self.assertEqual(b.board, a.board)
        self.assertEqual(b.score, a.score)
        self.assertEqual([p and p["cells"] for p in b.tray], [p and p["cells"] for p in a.tray])
        for _ in range(6):  # the same moves lead to the same new pieces
            a.place(*first_move(a))
            b.place(*first_move(b))
        self.assertEqual(b.board, a.board)
        self.assertEqual([p and p["cells"] for p in b.tray], [p and p["cells"] for p in a.tray])

    def test_quest_progress_survives_saving(self):
        a = Blast(seed=4, level=2)
        b = self.roundtrip(a)
        self.assertEqual((b.level, b.gems, b.gems_left), (a.level, a.gems, a.gems_left))

    def test_broken_save_is_rejected(self):
        d = Blast(seed=1).to_dict()
        d["board"] = d["board"][:3]
        with self.assertRaises(ValueError):
            Blast.from_dict(d)


if __name__ == "__main__":
    unittest.main()
