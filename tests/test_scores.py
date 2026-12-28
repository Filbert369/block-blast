import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import scores


class TestScores(unittest.TestCase):
    def setUp(self):
        self.old = scores.PATH
        scores.PATH = os.path.join(tempfile.mkdtemp(), "s.json")

    def tearDown(self):
        scores.PATH = self.old

    def test_submit_keeps_the_highest(self):
        self.assertEqual(scores.submit("classic-normal", 50), 50)
        self.assertEqual(scores.submit("classic-normal", 30), 50)
        self.assertEqual(scores.best("classic-normal"), 50)

    def test_settings_round_trip(self):
        scores.set_setting("theme", 2)
        self.assertEqual(scores.setting("theme", 0), 2)
        self.assertEqual(scores.setting("missing", "x"), "x")

    def test_reads_the_oldest_file_format(self):
        with open(scores.PATH, "w") as f:
            json.dump({"tetris": 9, "blast": 120}, f)
        self.assertEqual(scores.best("classic-normal"), 120)

    def test_keeps_the_score_from_the_previous_version(self):
        with open(scores.PATH, "w") as f:
            json.dump({"best": {"classic": 777}}, f)
        self.assertEqual(scores.best("classic-normal"), 777)
        self.assertEqual(scores.submit("classic-normal", 100), 777)
        self.assertEqual(scores.submit("classic-normal", 900), 900)

    def test_broken_file_is_ignored(self):
        with open(scores.PATH, "w") as f:
            f.write("not json")
        self.assertEqual(scores.best("classic-normal"), 0)
        self.assertEqual(scores.stats()["games"], 0)

    def test_stats_add_up(self):
        scores.add_stats({"moves": 10, "lines": 4, "best_combo": 2, "gems": 1}, 300)
        scores.add_stats({"moves": 5, "lines": 1, "best_combo": 5, "gems": 0}, 100)
        s = scores.stats()
        self.assertEqual((s["games"], s["score"], s["moves"], s["lines"], s["gems"]),
                         (2, 400, 15, 5, 1))
        self.assertEqual(s["best_combo"], 5)

    def test_saved_games_can_be_stored_and_cleared(self):
        scores.save_game("classic-normal", {"a": 1})
        scores.submit("classic-normal", 10)  # other writes must not erase the save
        self.assertEqual(scores.load_game("classic-normal"), {"a": 1})
        scores.clear_game("classic-normal")
        self.assertIsNone(scores.load_game("classic-normal"))


if __name__ == "__main__":
    unittest.main()
