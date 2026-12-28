"""Block Blast game screen (pygame). Drag pieces from the tray onto the board."""
import datetime
import math
import random

import pygame

import ai
import display
import scores
from blast import Blast, DIFFICULTIES, SIZE
from fx import Particles
from theme import THEMES

W, H = 480, 780
CELL = 52
BX = (W - SIZE * CELL) // 2
BY = 130
TRAY_Y = BY + SIZE * CELL + 24
TRAY_H = 130
SLOT_W = SIZE * CELL // 3
TRAY_CELL = 24
LIFT = 70  # drawn above the mouse so your pointer doesn't hide the piece
BTN_Y, BTN_H, BTN_W, BTN_GAP = 712, 44, 100, 5
BUTTONS = ("undo", "swap", "bomb", "hint")
TAB_Y, TAB_H, TAB_W, TAB_GAP = 4, 22, 56, 4
TABS = [("classic", "Classic"), ("time", "Time"), ("daily", "Daily"), ("quest", "Quest"),
        ("zen", "Zen"), ("ai", "AI"), ("menu", "Menu")]
MODE_KEYS = {pygame.K_1: "classic", pygame.K_2: "time", pygame.K_3: "daily",
             pygame.K_4: "quest", pygame.K_5: "zen", pygame.K_6: "ai"}
ANIM, POP, RET = 0.4, 0.18, 0.2
TIME_START, TIME_PER_LINE, TIME_CAP = 90.0, 2.0, 120.0
AI_DELAYS = [1.2, 0.6, 0.25, 0.08]
SAVEABLE = ("classic", "daily", "quest", "zen")


def best_key(mode, difficulty="normal"):
    """Scores are kept per mode and difficulty; the daily challenge per day."""
    if mode == "daily":
        return "daily-" + datetime.date.today().isoformat()
    if mode in ("zen", "ai"):
        return mode
    return f"{mode}-{difficulty}"


def new_game(mode, difficulty):
    if mode == "daily":
        return Blast(seed=datetime.date.today().toordinal(), mercy=False)
    if mode == "quest":
        return Blast(difficulty=difficulty, level=1)
    if mode == "zen":
        return Blast(difficulty="easy", zen=True)
    if mode == "ai":
        return Blast()
    return Blast(difficulty=difficulty)


# ---------------------------------------------------------------- geometry
def slot_rect(i):
    return pygame.Rect(BX + i * SLOT_W, TRAY_Y, SLOT_W - 8, TRAY_H)


def button_rect(i):
    return pygame.Rect(BX + i * (BTN_W + BTN_GAP), BTN_Y, BTN_W, BTN_H)


def tab_rect(i):
    return pygame.Rect(BX + i * (TAB_W + TAB_GAP), TAB_Y, TAB_W, TAB_H)


def drag_origin(piece, pos):
    """Top-left pixel of the dragged piece for a mouse position."""
    return (pos[0] - piece["w"] * CELL / 2,
            pos[1] - piece["h"] * CELL / 2 - LIFT)


def drop_cell(piece, pos):
    px, py = drag_origin(piece, pos)
    return round((py - BY) / CELL), round((px - BX) / CELL)


def cell_at(pos):
    j, i = int((pos[0] - BX) // CELL), int((pos[1] - BY) // CELL)
    return (i, j) if 0 <= i < SIZE and 0 <= j < SIZE else None


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


# ---------------------------------------------------------------- drawing helpers
def draw_cell(surface, x, y, size, color, alpha=255):
    size = int(size)
    if size < 4:
        return
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.rect(s, (*color, alpha), (1, 1, size - 2, size - 2), border_radius=size // 6)
    if alpha > 150 and size >= 16:
        light = tuple(min(255, c + 55) for c in color)
        pygame.draw.rect(s, (*light, alpha), (4, 4, size - 8, max(3, size // 5)),
                         border_radius=3)
    surface.blit(s, (int(x), int(y)))


def draw_gem(surface, cx, cy, r, T):
    pts = [(cx, cy - r), (cx + r * 0.8, cy), (cx, cy + r), (cx - r * 0.8, cy)]
    pygame.draw.polygon(surface, (255, 255, 255), pts)
    pygame.draw.polygon(surface, T["gold"], pts, 2)


def draw_piece(surface, piece, x0, y0, size, colors, alpha=255):
    for dr, dc in piece["cells"]:
        draw_cell(surface, x0 + dc * size, y0 + dr * size, size, colors[piece["color"]], alpha)


def draw_target(surface, T, game, piece, r, c, alpha, outline=None):
    """A piece shown on the board where it would land, with the lines it clears."""
    rows, cols = game.lines_after(piece, r, c)
    glow = {(i, j) for i in rows for j in range(SIZE)}
    glow |= {(i, j) for j in cols for i in range(SIZE)}
    for i, j in glow:
        draw_cell(surface, BX + j * CELL, BY + i * CELL, CELL, (255, 255, 255), 90)
    draw_piece(surface, piece, BX + c * CELL, BY + r * CELL, CELL, T["colors"], alpha)
    if outline:
        for dr, dc in piece["cells"]:
            rect = (BX + (c + dc) * CELL + 2, BY + (r + dr) * CELL + 2, CELL - 4, CELL - 4)
            pygame.draw.rect(surface, outline, rect, 2, border_radius=8)


def spawn_effects(fx, T, result):
    mid_y = BY + SIZE * CELL // 2
    lines = result["lines"]
    if lines:
        fx.popup(f"+{result['points']}", W // 2, mid_y, T["text"], 60)
        cheer = {1: "", 2: "Great!", 3: "Amazing!"}.get(lines, "Incredible!")
        if cheer:
            fx.popup(cheer, W // 2, mid_y - 50, T["gold"], 44)
        if result["combo"] > 1:
            fx.popup(f"COMBO x{result['combo']}", W // 2, mid_y + 50, T["gold"], 40)
    if result["all_clear"]:
        fx.popup("ALL CLEAR! +100", W // 2, mid_y - 100, (150, 255, 190), 48)
    if result["swap_earned"]:
        fx.popup("+1 Swap", W // 2, mid_y + 100, (150, 255, 190), 36)
    if result["bomb_earned"]:
        fx.popup("+1 Bomb", W // 2, mid_y + 130, (255, 150, 120), 36)
    if result["gems"]:
        n = result["gems"]
        fx.popup(f"+{n} gem{'s' if n > 1 else ''}", W // 2, mid_y + 160, (130, 230, 255), 36)


# ---------------------------------------------------------------- the screen
def draw(surf, s, mouse, fonts):
    big, mid, small, tiny, micro = fonts
    T, g = s.T, s.game
    colors = T["colors"]
    right = BX + SIZE * CELL
    surf.fill(T["bg"])

    # ---- mode tabs ----
    for i, (key, label) in enumerate(TABS):
        rect = tab_rect(i)
        active = key == s.mode
        hover = rect.collidepoint(mouse)
        pygame.draw.rect(surf, T["cell"] if (active or hover) else T["slot"], rect,
                         border_radius=8)
        color = T["gold"] if active else (T["text"] if hover else T["dim"])
        img = micro.render(label, True, color)
        surf.blit(img, img.get_rect(center=rect.center))

    # ---- header ----
    surf.blit(small.render("SCORE", True, T["dim"]), (BX, 36))
    surf.blit(big.render(str(g.score), True, T["text"]), (BX, 54))
    best_img = small.render(f"BEST  {max(s.best, g.score)}", True, T["dim"])
    surf.blit(best_img, best_img.get_rect(topright=(right, 36)))
    sub = {"classic": s.difficulty.upper(), "time": s.difficulty.upper(),
           "quest": s.difficulty.upper(), "daily": "SAME PIECES FOR ALL",
           "zen": "NO GAME OVER", "ai": f"AI PLAYING   SPEED {s.ai_speed + 1}"}[s.mode]
    sub_img = tiny.render(sub, True, T["dim"])
    surf.blit(sub_img, sub_img.get_rect(topright=(right, 56)))
    if g.combo >= 2:
        badge = mid.render(f"COMBO x{g.combo}", True, T["gold"])
        rect = badge.get_rect(topright=(right, 74))
        surf.blit(badge, rect)
        chances = max(0, 3 - g.since_clear)  # moves left before the combo resets
        for k in range(3):
            pygame.draw.circle(surf, T["gold"] if k < chances else T["cell"],
                               (rect.left - 14 - k * 14, rect.centery), 5)
    if s.mode == "time":
        secs = max(0, math.ceil(s.time_left))
        color = T["text"] if secs > 10 else (240, 100, 100)
        img = mid.render(f"{secs // 60}:{secs % 60:02d}", True, color)
        surf.blit(img, img.get_rect(center=(W // 2, 70)))
        pygame.draw.rect(surf, T["cell"], (BX, 108, SIZE * CELL, 8), border_radius=4)
        frac = max(0.0, min(1.0, s.time_left / TIME_START))
        if frac > 0:
            pygame.draw.rect(surf, color, (BX, 108, int(SIZE * CELL * frac), 8),
                             border_radius=4)
    elif s.mode == "quest":
        img = tiny.render(f"LEVEL {g.level}", True, T["dim"])
        surf.blit(img, img.get_rect(center=(W // 2, 62)))
        draw_gem(surf, W // 2 - 30, 86, 10, T)
        img = mid.render(f"{g.gems_total - g.gems_left}/{g.gems_total}", True, T["text"])
        surf.blit(img, img.get_rect(midleft=(W // 2 - 14, 86)))

    # ---- board ----
    pygame.draw.rect(surf, T["board"], (BX - 6, BY - 6, SIZE * CELL + 12, SIZE * CELL + 12),
                     border_radius=12)
    for i in range(SIZE):
        for j in range(SIZE):
            x, y = BX + j * CELL, BY + i * CELL
            color_idx = g.board[i][j]
            if color_idx is None:
                pygame.draw.rect(surf, T["cell"], (x + 2, y + 2, CELL - 4, CELL - 4),
                                 border_radius=6)
            else:
                draw_cell(surf, x, y, CELL, colors[color_idx])
                if (i, j) in g.gems:
                    draw_gem(surf, x + CELL // 2, y + CELL // 2, 14, T)

    # new blocks pop in
    for p in s.pops:
        f = p["t"] / POP
        size = CELL * (1 + 0.16 * math.sin(math.pi * f))
        cx, cy = BX + p["j"] * CELL + CELL / 2, BY + p["i"] * CELL + CELL / 2
        draw_cell(surf, cx - size / 2, cy - size / 2, size, colors[p["color"]])

    # cleared cells wait for their turn in the wave, flash white, then shrink away
    for a in s.anims:
        cx, cy = BX + a["j"] * CELL + CELL // 2, BY + a["i"] * CELL + CELL // 2
        if a["t"] < 0:
            draw_cell(surf, cx - CELL // 2, cy - CELL // 2, CELL, colors[a["color"]])
            continue
        f = a["t"] / ANIM
        size = max(4, int(CELL * (1 - f * 0.9)))
        color = (255, 255, 255) if f < 0.2 else colors[a["color"]]
        draw_cell(surf, cx - size // 2, cy - size // 2, size, color, int(255 * (1 - f)))
        if a["gem"]:
            draw_gem(surf, cx, cy, 14 * (1 + f), T)

    # bomb target, drag preview, hint and AI plan
    if s.bomb_armed and not s.over:
        cell = cell_at(mouse)
        if cell:
            for i in range(max(0, cell[0] - 1), min(SIZE, cell[0] + 2)):
                for j in range(max(0, cell[1] - 1), min(SIZE, cell[1] + 2)):
                    draw_cell(surf, BX + j * CELL, BY + i * CELL, CELL, (255, 80, 60), 130)
    if s.dragging is not None and g.tray[s.dragging] is not None and not s.over:
        piece = g.tray[s.dragging]
        r, c = drop_cell(piece, mouse)
        if g.can_place(piece, r, c):
            draw_target(surf, T, g, piece, r, c, 120)
    pulse = 0.5 + 0.5 * math.sin(s.clock * 6)
    hint_slot = None
    if s.hint and not s.over:
        slot, r, c = s.hint["move"]
        piece = g.tray[slot]
        if piece is not None:
            draw_target(surf, T, g, piece, r, c, int(70 + 90 * pulse), T["gold"])
            hint_slot = slot
    if s.ai_plan and not s.over:
        slot, r, c = s.ai_plan
        piece = g.tray[slot]
        if piece is not None:
            draw_target(surf, T, g, piece, r, c, 150, T["gold"])
            hint_slot = slot

    # ---- tray ----
    if not s.over and s.mode != "ai" and not g.level_done:
        if s.bomb_armed:
            msg = "Click a block to blast 3x3  (right-click cancels)"
            color = (255, 150, 120)
        elif g.stuck() and (g.swaps_left > 0 or g.zen):
            msg, color = "No moves! Press S to swap", (240, 100, 100)
        else:
            msg = color = None
        if msg:
            img = tiny.render(msg, True, color)
            surf.blit(img, img.get_rect(center=(W // 2, TRAY_Y - 10)))
    hidden = {s.dragging, s.ret["slot"] if s.ret else None}
    for i, piece in enumerate(g.tray):
        rect = slot_rect(i)
        pygame.draw.rect(surf, T["slot"], rect, border_radius=12)
        if i == hint_slot:
            pygame.draw.rect(surf, T["gold"], rect, 2, border_radius=12)
        if piece is None or i in hidden:
            continue
        dim = not g.fits_anywhere(piece)
        x0 = rect.centerx - piece["w"] * TRAY_CELL / 2
        y0 = rect.centery - piece["h"] * TRAY_CELL / 2
        draw_piece(surf, piece, x0, y0, TRAY_CELL, colors, 70 if dim else 255)

    # ---- buttons ----
    free = g.zen
    playing = not s.over and s.mode != "ai" and not g.level_done
    can_undo = ((free or g.undos_left > 0) and g.history is not None
                and not s.timed_out and s.mode != "ai")
    buttons = [
        ("Undo free" if free else f"Undo x{g.undos_left}", "U", can_undo),
        ("Swap free" if free else f"Swap x{g.swaps_left}", "S",
         playing and (free or g.swaps_left > 0)),
        ("Bomb free" if free else f"Bomb x{g.bombs_left}", "B",
         playing and (free or g.bombs_left > 0)),
        ("Hint", "H", playing),
    ]
    for i, (label, hint, enabled) in enumerate(buttons):
        rect = button_rect(i)
        hover = enabled and rect.collidepoint(mouse)
        armed = hint == "B" and s.bomb_armed
        pygame.draw.rect(surf, (150, 60, 50) if armed else (T["cell"] if hover else T["slot"]),
                         rect, border_radius=10)
        img = tiny.render(label, True, T["text"] if enabled else T["dim"])
        surf.blit(img, img.get_rect(center=(rect.centerx, rect.y + 16)))
        img = micro.render(hint, True, T["dim"])
        surf.blit(img, img.get_rect(center=(rect.centerx, rect.y + 33)))
    footer = ("Up / Down  change AI speed     R  restart     Esc  menu" if s.mode == "ai"
              else "T theme   M sound   P pause   R restart   Esc menu")
    img = micro.render(footer, True, T["dim"])
    surf.blit(img, img.get_rect(center=(W // 2, 769)))

    # ---- piece in your hand (or flying back to the tray), then effects ----
    if s.dragging is not None and g.tray[s.dragging] is not None:
        piece = g.tray[s.dragging]
        px, py = drag_origin(piece, mouse)
        draw_piece(surf, piece, px, py, CELL, colors)
    if s.ret and g.tray[s.ret["slot"]] is not None:
        piece = g.tray[s.ret["slot"]]
        f = ease_out(s.ret["t"] / RET)
        rect = slot_rect(s.ret["slot"])
        tx = rect.centerx - piece["w"] * TRAY_CELL / 2
        ty = rect.centery - piece["h"] * TRAY_CELL / 2
        size = CELL + (TRAY_CELL - CELL) * f
        # keep the piece centred on its own centre as it shrinks
        cx0 = s.ret["x"] + piece["w"] * CELL / 2
        cy0 = s.ret["y"] + piece["h"] * CELL / 2
        cx1, cy1 = tx + piece["w"] * TRAY_CELL / 2, ty + piece["h"] * TRAY_CELL / 2
        cx, cy = cx0 + (cx1 - cx0) * f, cy0 + (cy1 - cy0) * f
        draw_piece(surf, piece, cx - piece["w"] * size / 2, cy - piece["h"] * size / 2,
                   size, colors)
    s.fx.draw(surf)

    # ---- overlays ----
    def shade():
        sh = pygame.Surface((W, H), pygame.SRCALPHA)
        sh.fill((*T["bg"], 215))
        surf.blit(sh, (0, 0))

    def lines(rows):
        for text, font, color, y in rows:
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(W // 2, y)))

    st = g.stats
    if s.over:
        shade()
        if s.timed_out:
            title = "TIME UP"
        elif g.level:
            title = f"GAME OVER   LEVEL {g.level}"
        else:
            title = "NO MORE MOVES"
        rows = [
            (title, big if len(title) < 16 else mid, (240, 100, 100), H // 2 - 130),
            (f"Score  {g.score}", mid, T["text"], H // 2 - 60),
            ("NEW BEST!" if g.score > s.start_best and g.score > 0
             else f"Best  {max(s.best, g.score)}", mid, T["gold"], H // 2 - 24),
            (f"Moves {st['moves']}    Lines {st['lines']}    Best combo x{st['best_combo']}",
             small, T["dim"], H // 2 + 20),
        ]
        if not s.timed_out and g.history is not None and (g.zen or g.undos_left > 0):
            rows.append(("Press U to undo your last move", small, T["text"], H // 2 + 64))
        rows.append(("Click or press R to play again", small, T["dim"], H // 2 + 108))
        rows.append(("1-6 switch mode        Esc  menu", small, T["dim"], H // 2 + 136))
        lines(rows)
    elif g.level_done:
        shade()
        lines([
            (f"LEVEL {g.level} COMPLETE!", mid, T["gold"], H // 2 - 70),
            (f"All {g.gems_total} gems collected", small, T["text"], H // 2 - 30),
            (f"Bonus +{100 * g.level}", mid, (150, 255, 190), H // 2 + 10),
            (f"Click or press Enter for level {g.level + 1}", small, T["dim"], H // 2 + 60),
        ])
    elif s.paused:
        shade()
        lines([("PAUSED", big, T["text"], H // 2 - 20),
               ("Press P to continue", small, T["dim"], H // 2 + 30)])


class Session:
    """One play session of one mode: the game plus all the animation state."""

    def __init__(self, mode, snd):
        self.mode = mode
        self.snd = snd
        d = scores.setting("difficulty", "normal")
        self.difficulty = d if d in DIFFICULTIES else "normal"
        self.theme_idx = int(scores.setting("theme", 0)) % len(THEMES)
        self.ai_speed = 1
        self.clock = 0.0
        self.reset(resume=True)

    # ---- properties ----
    @property
    def T(self):
        return THEMES[self.theme_idx]

    @property
    def key(self):
        return best_key(self.mode, self.difficulty)

    @property
    def over(self):
        return self.game.game_over or self.timed_out

    # ---- starting and saving ----
    def reset(self, resume=False):
        game, resumed = None, False
        if resume and self.mode in SAVEABLE:
            data = scores.load_game(self.key)
            if data:
                try:
                    game = Blast.from_dict(data)
                    resumed = not game.game_over
                except (KeyError, TypeError, ValueError, IndexError):
                    game = None
                if not resumed:
                    game = None
                    scores.clear_game(self.key)
        if game is None:
            if self.mode in SAVEABLE:
                scores.clear_game(self.key)
            game = new_game(self.mode, self.difficulty)
        self.game = game
        self.fx = Particles()
        self.anims, self.pops = [], []
        self.ret = self.hint = self.ai_plan = None
        self.dragging = None
        self.bomb_armed = self.paused = self.timed_out = self.submitted = False
        self.time_left = TIME_START
        self.ai_timer = 0.0
        self.shake_t = self.shake_dur = self.shake_mag = 0.0
        self.best = self.start_best = scores.best(self.key)
        if resumed:
            self.fx.popup("Game resumed", W // 2, BY + 4 * CELL, self.T["gold"], 40)

    def restart(self):
        self.reset(resume=False)

    def persist(self):
        """Keep a game in progress on disk so you can come back to it."""
        if self.mode not in SAVEABLE:
            return
        fresh = self.game.stats["moves"] == 0 and self.game.level <= 1
        if self.over or fresh:
            scores.clear_game(self.key)
        else:
            scores.save_game(self.key, self.game.to_dict())

    def leave(self, target):
        if self.game.score > 0:
            scores.submit(self.key, self.game.score)
        self.persist()
        return target

    # ---- power-ups ----
    def do_undo(self):
        if self.mode == "ai" or self.timed_out or not self.game.undo():
            return
        self.submitted = False
        self.dragging = self.hint = None
        self.anims.clear()
        self.snd.play("swap")
        self.persist()

    def do_swap(self):
        if self.mode == "ai" or self.timed_out or self.paused or not self.game.swap():
            return
        self.dragging = self.hint = None
        self.snd.play("swap")
        self.fx.popup("New pieces!", W // 2, TRAY_Y - 30, self.T["gold"], 32)
        self.persist()

    def do_bomb(self):
        g = self.game
        if self.mode == "ai" or self.over or self.paused or g.level_done:
            return
        if g.zen or g.bombs_left > 0:
            self.bomb_armed = not self.bomb_armed
            self.dragging = None

    def do_hint(self):
        g = self.game
        if self.mode == "ai" or self.over or self.paused or g.level_done:
            return
        move = ai.plan(g)
        if move:
            self.hint = {"move": move, "t": 0.0}
            self.snd.play("swap")
        else:
            self.fx.popup("No moves left", W // 2, TRAY_Y - 30, self.T["gold"], 32)

    def do_theme(self):
        self.theme_idx = (self.theme_idx + 1) % len(THEMES)
        scores.set_setting("theme", self.theme_idx)

    def do_sound(self):
        self.snd.enabled = not self.snd.enabled
        scores.set_setting("sound", self.snd.enabled)

    def advance_level(self):
        if self.game.next_level():
            self.snd.play("levelup")
            self.anims.clear()
            self.hint = None
            self.fx.popup(f"Level {self.game.level}", W // 2, BY + 4 * CELL, self.T["gold"], 56)
            self.persist()

    # ---- what happens after a move ----
    def _queue_clear(self, cleared, center, gem_cells):
        ci, cj = center
        for (i, j), color in cleared.items():
            delay = min(0.3, 0.025 * (abs(i - ci) + abs(j - cj)))
            self.anims.append({"i": i, "j": j, "color": color, "t": -delay,
                               "burst": False, "gem": (i, j) in gem_cells})

    def _shake(self, dur, mag):
        self.shake_t = self.shake_dur = dur
        self.shake_mag = mag

    def after_move(self, result):
        placed = result["placed"]
        center = (sum(i for i, _ in placed) / len(placed),
                  sum(j for _, j in placed) / len(placed))
        spawn_effects(self.fx, self.T, result)
        self._queue_clear(result["cleared"], center, result["gem_cells"])
        for i, j in placed:
            if (i, j) not in result["cleared"]:
                self.pops.append({"i": i, "j": j, "color": self.game.board[i][j], "t": 0.0})
        lines = result["lines"]
        if not lines:
            self.snd.play("place")
        else:
            self.snd.play(f"clear{min(lines, 4)}")
            if result["combo"] >= 2:
                self.snd.play("combo")
        if result["all_clear"]:
            self.snd.play("allclear")
        if result["level_complete"]:
            self.snd.play("levelup")
        if self.mode == "time" and lines:
            bonus = TIME_PER_LINE * lines
            self.time_left = min(TIME_CAP, self.time_left + bonus)
            self.fx.popup(f"+{int(bonus)}s", W // 2, 84, self.T["text"], 32)
        if result["all_clear"] or lines >= 3:
            self._shake(0.4, 10)
        elif lines == 2:
            self._shake(0.25, 5)
        self.hint = None
        self.persist()

    def detonate(self, i, j):
        result = self.game.bomb(i, j)
        self.bomb_armed = False
        if not result:
            self.snd.play("error")
            return
        self.fx.popup(f"+{result['points']}", W // 2, BY + 4 * CELL, self.T["text"], 56)
        if result["gems"]:
            n = result["gems"]
            self.fx.popup(f"+{n} gem{'s' if n > 1 else ''}", W // 2, BY + 4 * CELL + 50,
                          (130, 230, 255), 36)
        self._queue_clear(result["cleared"], (i, j), result["gem_cells"])
        self.snd.play("bomb")
        self._shake(0.3, 8)
        self.hint = None
        self.persist()

    # ---- input ----
    def handle(self, event):
        """Returns None, or where to go next: 'menu', 'quit' or another mode."""
        g = self.game
        if event.type == pygame.QUIT:
            return self.leave("quit")
        if event.type == pygame.KEYDOWN:
            k = event.key
            if k == pygame.K_ESCAPE:
                if self.bomb_armed:
                    self.bomb_armed = False
                    return None
                return self.leave("menu")
            if k in MODE_KEYS:
                return self.leave(MODE_KEYS[k]) if MODE_KEYS[k] != self.mode else None
            if k == pygame.K_r:
                self.restart()
            elif k == pygame.K_p and not self.over:
                self.paused = not self.paused
            elif k == pygame.K_u:
                self.do_undo()
            elif k == pygame.K_s:
                self.do_swap()
            elif k == pygame.K_b:
                self.do_bomb()
            elif k == pygame.K_h:
                self.do_hint()
            elif k == pygame.K_t:
                self.do_theme()
            elif k == pygame.K_m:
                self.do_sound()
            elif k in (pygame.K_RETURN, pygame.K_SPACE) and g.level_done and not self.over:
                self.advance_level()
            elif k == pygame.K_UP and self.mode == "ai":
                self.ai_speed = min(len(AI_DELAYS) - 1, self.ai_speed + 1)
            elif k == pygame.K_DOWN and self.mode == "ai":
                self.ai_speed = max(0, self.ai_speed - 1)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            self.bomb_armed = False
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return self.click(display.to_logical(event.pos))
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.release(display.to_logical(event.pos))
        return None

    def click(self, pos):
        g = self.game
        for i, (key, _) in enumerate(TABS):
            if tab_rect(i).collidepoint(pos):
                if key == "menu":
                    return self.leave("menu")
                return self.leave(key) if key != self.mode else None
        actions = {"undo": self.do_undo, "swap": self.do_swap,
                   "bomb": self.do_bomb, "hint": self.do_hint}
        for i, name in enumerate(BUTTONS):
            if button_rect(i).collidepoint(pos):
                actions[name]()
                return None
        if self.over:
            self.restart()
        elif g.level_done:
            self.advance_level()
        elif self.paused or self.mode == "ai":
            pass
        elif self.bomb_armed:
            cell = cell_at(pos)
            if cell:
                self.detonate(*cell)
        else:
            for i, piece in enumerate(g.tray):
                if piece is not None and slot_rect(i).collidepoint(pos):
                    self.dragging = i
        return None

    def release(self, pos):
        i, self.dragging = self.dragging, None
        if i is None or self.over or self.paused or self.game.level_done:
            return
        piece = self.game.tray[i]
        if piece is None:
            return
        r, c = drop_cell(piece, pos)
        result = self.game.place(i, r, c)
        if result:
            self.after_move(result)
        else:  # not a legal spot: the piece slides back to the tray
            ox, oy = drag_origin(piece, pos)
            self.ret = {"slot": i, "x": ox, "y": oy, "t": 0.0}
            if pos[1] < TRAY_Y:
                self.snd.play("error")

    # ---- per frame ----
    def update(self, dt):
        g = self.game
        self.clock += dt
        self.fx.update(dt)
        for a in self.anims:
            a["t"] += dt
            if a["t"] >= 0 and not a["burst"]:
                a["burst"] = True
                self.fx.burst(BX + a["j"] * CELL + CELL // 2, BY + a["i"] * CELL + CELL // 2,
                              self.T["colors"][a["color"]], n=6)
        self.anims = [a for a in self.anims if a["t"] < ANIM]
        for p in self.pops:
            p["t"] += dt
        self.pops = [p for p in self.pops if p["t"] < POP]
        if self.ret:
            self.ret["t"] += dt
            if self.ret["t"] >= RET:
                self.ret = None
        if self.hint:
            self.hint["t"] += dt
            if self.hint["t"] > 8:
                self.hint = None
        if self.shake_t > 0:
            self.shake_t -= dt

        running = not self.over and not self.paused and not g.level_done
        if self.mode == "time" and running:
            self.time_left -= dt
            if self.time_left <= 0:
                self.time_left, self.timed_out = 0.0, True
        if self.mode == "ai" and running:
            self._ai_step(dt)

        if self.over and not self.submitted:
            self.submitted = True
            self.best = scores.submit(self.key, g.score)
            if self.mode != "ai":
                scores.add_stats(g.stats, g.score)
            self.persist()
            self.snd.play("gameover")

    def _ai_step(self, dt):
        g = self.game
        self.ai_timer += dt
        delay = AI_DELAYS[self.ai_speed]
        if self.ai_plan is None and self.ai_timer >= delay * 0.5:
            move = ai.plan(g)
            if move is not None:
                self.ai_plan = move
            elif g.swaps_left > 0 and g.swap():
                self.snd.play("swap")
                self.ai_timer = 0.0
            else:
                g.game_over = True
        elif self.ai_plan is not None and self.ai_timer >= delay:
            slot, r, c = self.ai_plan
            self.ai_plan, self.ai_timer = None, 0.0
            result = g.place(slot, r, c)
            if result:
                self.after_move(result)

    def shake_offset(self):
        if self.shake_t <= 0:
            return 0, 0
        m = int(self.shake_mag * self.shake_t / self.shake_dur)
        return (random.randint(-m, m), random.randint(-m, m)) if m > 0 else (0, 0)


def run(mode, snd):
    """Play one mode. Returns 'menu', 'quit', or the name of another mode to switch to."""
    screen = display.open_window(W, H, "Block Blast")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 64), pygame.font.Font(None, 34),
             pygame.font.Font(None, 24), pygame.font.Font(None, 21),
             pygame.font.Font(None, 18))
    canvas = pygame.Surface((W, H))
    s = Session(mode, snd)

    while True:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            target = s.handle(event)
            if target:
                return target
        s.update(dt)
        draw(canvas, s, display.to_logical(pygame.mouse.get_pos()), fonts)
        display.present(screen, canvas, s.T["bg"], s.shake_offset())
        pygame.display.flip()
