"""Tests for the game screen logic. They run without a real window or sound card."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pygame

import blast_ui
import scores
from blast import SIZE, _piece
from sound import Sound


def first_move(g):
    for slot, p in enumerate(g.tray):
        if p is None:
            continue
        for r in range(SIZE):
            for c in range(SIZE):
                if g.can_place(p, r, c):
                    return slot, r, c


class UITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.snd = Sound(False)
        cls.fonts = (pygame.font.Font(None, 64), pygame.font.Font(None, 34),
                     pygame.font.Font(None, 24), pygame.font.Font(None, 21),
                     pygame.font.Font(None, 18))

    def setUp(self):
        self.old = scores.PATH
        scores.PATH = os.path.join(tempfile.mkdtemp(), "s.json")

    def tearDown(self):
        scores.PATH = self.old

    def session(self, mode):
        return blast_ui.Session(mode, self.snd)

    def make_move(self, s):
        result = s.game.place(*first_move(s.game))
        s.after_move(result)
        return result


class TestSessions(UITest):
    def test_every_mode_draws_without_errors(self):
        surf = pygame.Surface((blast_ui.W, blast_ui.H))
        for mode in ("classic", "time", "daily", "quest", "zen", "ai"):
            s = self.session(mode)
            s.hint = {"move": first_move(s.game), "t": 0.0}
            s.bomb_armed = mode in ("zen", "classic")
            blast_ui.draw(surf, s, (240, 300), self.fonts)
            s.paused = True
            blast_ui.draw(surf, s, (240, 300), self.fonts)
            s.paused, s.game.game_over = False, True
            blast_ui.draw(surf, s, (240, 300), self.fonts)

    def test_a_game_in_progress_is_saved_and_resumed(self):
        s = self.session("classic")
        self.make_move(s)
        score = s.game.score
        self.assertEqual(s.leave("menu"), "menu")
        again = self.session("classic")
        self.assertEqual(again.game.score, score)
        self.assertEqual(again.game.stats["moves"], 1)

    def test_a_finished_game_is_not_resumed(self):
        s = self.session("classic")
        self.make_move(s)
        s.game.game_over = True
        s.update(0.01)
        self.assertEqual(self.session("classic").game.stats["moves"], 0)

    def test_restart_discards_the_save(self):
        s = self.session("classic")
        self.make_move(s)
        s.restart()
        self.assertEqual(self.session("classic").game.stats["moves"], 0)

    def test_a_bad_save_is_ignored(self):
        scores.save_game(blast_ui.best_key("classic", "normal"), {"junk": 1})
        self.assertEqual(self.session("classic").game.score, 0)

    def test_difficulties_keep_separate_scores(self):
        self.assertNotEqual(blast_ui.best_key("classic", "easy"),
                            blast_ui.best_key("classic", "hard"))
        self.assertEqual(blast_ui.best_key("zen", "hard"), "zen")


class TestInteraction(UITest):
    def test_an_illegal_drop_slides_the_piece_back(self):
        s = self.session("classic")
        s.dragging = 0
        s.release((5, 5))
        self.assertIsNotNone(s.ret)
        self.assertEqual(s.game.stats["moves"], 0)
        s.update(blast_ui.RET + 0.01)
        self.assertIsNone(s.ret)

    def test_a_legal_drop_places_the_piece_and_animates(self):
        s = self.session("classic")
        slot, r, c = first_move(s.game)
        piece = s.game.tray[slot]
        s.dragging = slot
        ox, oy = blast_ui.BX + c * blast_ui.CELL, blast_ui.BY + r * blast_ui.CELL
        pos = (ox + piece["w"] * blast_ui.CELL / 2, oy + piece["h"] * blast_ui.CELL / 2 + blast_ui.LIFT)
        s.release(pos)
        self.assertEqual(s.game.stats["moves"], 1)
        self.assertTrue(s.pops or s.anims)

    def test_hint_points_at_a_legal_move(self):
        s = self.session("classic")
        s.do_hint()
        slot, r, c = s.hint["move"]
        self.assertTrue(s.game.can_place(s.game.tray[slot], r, c))
        self.make_move(s)
        self.assertIsNone(s.hint)  # the hint goes away once the board changes

    def test_bomb_arms_then_blasts_where_you_click(self):
        s = self.session("zen")
        s.game.board[3][3] = 2
        s.do_bomb()
        self.assertTrue(s.bomb_armed)
        s.detonate(3, 3)
        self.assertFalse(s.bomb_armed)
        self.assertIsNone(s.game.board[3][3])
        self.assertTrue(s.anims)

    def test_bomb_button_needs_a_charge_outside_zen(self):
        s = self.session("classic")
        s.do_bomb()
        self.assertFalse(s.bomb_armed)

    def test_quest_levels_advance(self):
        s = self.session("quest")
        s.game.level_done = True
        s.advance_level()
        self.assertEqual(s.game.level, 2)

    def test_leaving_saves_the_best_score(self):
        s = self.session("classic")
        self.make_move(s)
        s.leave("menu")
        self.assertGreater(scores.best(s.key), 0)

    def test_mode_switch_keys(self):
        s = self.session("classic")
        ev = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2)
        self.assertEqual(s.handle(ev), "time")
        ev = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1)
        self.assertIsNone(s.handle(ev))  # already in Classic


class TestModes(UITest):
    def test_time_attack_counts_down_and_ends(self):
        s = self.session("time")
        s.update(1.0)
        self.assertAlmostEqual(s.time_left, blast_ui.TIME_START - 1.0, places=2)
        s.time_left = 0.05
        s.update(0.1)
        self.assertTrue(s.timed_out)
        self.assertTrue(s.over)

    def test_a_cleared_line_adds_time(self):
        s = self.session("time")
        s.game.board[0] = [1] * (SIZE - 1) + [None]
        s.game.board[7][0] = 4
        s.game.tray = [_piece(["X"], 2)] * 3
        before = s.time_left
        s.after_move(s.game.place(0, 0, SIZE - 1))
        self.assertEqual(s.time_left, before + blast_ui.TIME_PER_LINE)

    def test_ai_plays_a_real_game_by_itself(self):
        s = self.session("ai")
        for _ in range(400):
            s.update(0.3)
        self.assertGreater(s.game.stats["moves"], 10)
        self.assertGreater(s.game.score, 0)

    def test_the_ai_is_not_counted_in_your_stats(self):
        s = self.session("ai")
        s.game.game_over = True
        s.update(0.01)
        self.assertEqual(scores.stats()["games"], 0)

    def test_finished_games_are_counted_in_your_stats(self):
        s = self.session("classic")
        self.make_move(s)
        s.game.game_over = True
        s.update(0.01)
        self.assertEqual(scores.stats()["games"], 1)

    def test_daily_is_the_same_game_for_everyone(self):
        a, b = self.session("daily"), self.session("daily")
        self.assertEqual([p["cells"] for p in a.game.tray], [p["cells"] for p in b.game.tray])


if __name__ == "__main__":
    unittest.main()
