import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ai
import train_ai
from blast import Blast, SIZE, _piece


class TestBitboard(unittest.TestCase):
    def test_to_bits_uses_row_times_8_plus_col(self):
        board = [[None] * SIZE for _ in range(SIZE)]
        board[2][5] = 3
        self.assertEqual(ai.to_bits(board), 1 << 21)

    def test_isolated_hole_is_detected(self):
        occ = ai.FULL & ~(1 << (3 * 8 + 3))
        filled, isolated, _, _ = ai.features(occ)
        self.assertEqual((filled, isolated), (63, 1))

    def test_an_empty_board_has_no_holes(self):
        self.assertEqual(ai.features(0), (0, 0, 0, 0))

    def test_apply_mask_clears_full_lines(self):
        occ = ai.ROW[0] & ~1
        new, n = ai.apply_mask(occ, 1)
        self.assertEqual((new, n), (0, 1))


class TestPlan(unittest.TestCase):
    def test_plan_returns_a_legal_move(self):
        g = Blast(seed=1)
        slot, r, c = ai.plan(g)
        self.assertTrue(g.can_place(g.tray[slot], r, c))

    def test_plan_takes_an_obvious_line(self):
        g = Blast(seed=1)
        g.board[0] = [1] * (SIZE - 1) + [None]
        g.board[7][0] = 4
        g.tray = [_piece(["XX"], 0), _piece(["X"], 2), _piece(["XX", "XX"], 3)]
        result = g.place(*ai.plan(g))
        self.assertEqual(result["lines"], 1)

    def test_plan_is_none_when_nothing_fits(self):
        g = Blast(seed=1)
        g.board = [[1 if (i + j) % 2 == 0 else None for j in range(SIZE)] for i in range(SIZE)]
        g.tray = [_piece(["XX"], 0), _piece(["XX"], 0), _piece(["XX"], 0)]
        self.assertIsNone(ai.plan(g))

    def test_ai_beats_random_play(self):
        def random_game(seed):
            g, rng, n = Blast(seed=seed), random.Random(seed), 0
            while not g.game_over and n < 60:
                moves = [(s, r, c) for s, p in enumerate(g.tray) if p
                         for r in range(SIZE) for c in range(SIZE) if g.can_place(p, r, c)]
                if not moves:
                    break
                g.place(*rng.choice(moves))
                n += 1
            return g.score
        seeds = (1, 2, 3)
        ai_total = sum(ai.play_game(seed=s, max_moves=60)[0] for s in seeds)
        self.assertGreater(ai_total, 2 * sum(random_game(s) for s in seeds))


class TestWeights(unittest.TestCase):
    def test_weights_round_trip_and_bad_files_fall_back(self):
        old = ai.WEIGHTS_PATH
        ai.WEIGHTS_PATH = os.path.join(tempfile.mkdtemp(), "w.json")
        try:
            ai._cache.clear()
            self.assertEqual(ai.load_weights(), ai.DEFAULT_WEIGHTS)
            ai.save_weights([1, 2, 3, 4, 5], score=9)
            self.assertEqual(ai.load_weights(), [1.0, 2.0, 3.0, 4.0, 5.0])
            with open(ai.WEIGHTS_PATH, "w") as f:
                f.write("garbage")
            ai._cache.clear()
            self.assertEqual(ai.load_weights(), ai.DEFAULT_WEIGHTS)
        finally:
            ai.WEIGHTS_PATH = old
            ai._cache.clear()


class TestTraining(unittest.TestCase):
    def test_mutation_and_crossover_keep_the_shape(self):
        rng = random.Random(1)
        a, b = [1.0] * 5, [2.0] * 5
        self.assertEqual(len(train_ai.mutate(a, rng)), 5)
        child = train_ai.crossover(a, b, rng)
        self.assertEqual(len(child), 5)
        self.assertTrue(all(x in (1.0, 2.0) for x in child))

    def test_a_tiny_training_run_finishes(self):
        weights, score, default_score, history = train_ai.evolve(
            pop_size=4, seconds=0, games=1, max_moves=15, validation_games=1,
            seed=1, log=lambda *_: None)
        self.assertEqual(len(weights), 5)
        self.assertEqual(len(history), 1)


if __name__ == "__main__":
    unittest.main()
