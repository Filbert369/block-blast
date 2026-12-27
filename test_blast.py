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

    def _checkerboard(self):
        # every empty cell is isolated, so a 2-block piece never fits
        self.g.board = [[1 if (i + j) % 2 == 0 else None for j in range(SIZE)]
                        for i in range(SIZE)]
        self.g.tray = [_piece(["X"], 0), _piece(["XX"], 0), _piece(["XX"], 0)]

    def test_game_over_when_nothing_fits_and_no_swaps(self):
        self._checkerboard()
        self.g.swaps_left = 0
        self.g.place(0, 0, 1)
        self.assertTrue(self.g.game_over)

    def test_a_swap_charge_keeps_you_alive(self):
        self._checkerboard()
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
        self._checkerboard()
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


if __name__ == "__main__":
    unittest.main()
