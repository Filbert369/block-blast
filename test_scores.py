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
        self.assertEqual(scores.submit("classic", 50), 50)
        self.assertEqual(scores.submit("classic", 30), 50)
        self.assertEqual(scores.best("classic"), 50)

    def test_settings_round_trip(self):
        scores.set_setting("theme", 2)
        self.assertEqual(scores.setting("theme", 0), 2)
        self.assertEqual(scores.setting("missing", "x"), "x")

    def test_reads_the_older_file_format(self):
        with open(scores.PATH, "w") as f:
            json.dump({"tetris": 9, "blast": 120}, f)
        self.assertEqual(scores.best("classic"), 120)

    def test_broken_file_is_ignored(self):
        with open(scores.PATH, "w") as f:
            f.write("not json")
        self.assertEqual(scores.best("classic"), 0)


if __name__ == "__main__":
    unittest.main()
