"""Block Blast screen (pygame). Drag pieces from the tray onto the board."""
import datetime
import math
import random

import pygame

import scores
from blast import Blast, SIZE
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
BTN_Y, BTN_H, BTN_W, BTN_GAP = 712, 48, 100, 5
BUTTONS = ("undo", "swap", "theme", "sound")
TAB_Y, TAB_H = 4, 22
TABS = [("classic", "1  Classic"), ("time", "2  Time Attack"),
        ("daily", "3  Daily"), ("menu", "Esc  Menu")]
MODE_KEYS = {pygame.K_1: "classic", pygame.K_2: "time", pygame.K_3: "daily"}
ANIM = 0.4
TIME_START, TIME_PER_LINE, TIME_CAP = 90.0, 2.0, 120.0
MODE_NAMES = {"classic": "CLASSIC", "time": "TIME ATTACK", "daily": "DAILY CHALLENGE"}


def best_key(mode):
    """Daily challenge keeps a separate best for each day."""
    return "daily-" + datetime.date.today().isoformat() if mode == "daily" else mode


def new_game(mode):
    if mode == "daily":
        return Blast(seed=datetime.date.today().toordinal(), mercy=False)
    return Blast()


def draw_cell(surface, x, y, size, color, alpha=255):
    size = int(size)
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.rect(s, (*color, alpha), (1, 1, size - 2, size - 2), border_radius=size // 6)
    if alpha > 150 and size >= 16:
        light = tuple(min(255, c + 55) for c in color)
        pygame.draw.rect(s, (*light, alpha), (4, 4, size - 8, max(3, size // 5)),
                         border_radius=3)
    surface.blit(s, (int(x), int(y)))


def slot_rect(i):
    return pygame.Rect(BX + i * SLOT_W, TRAY_Y, SLOT_W - 8, TRAY_H)


def tab_rect(i):
    return pygame.Rect(BX + i * (BTN_W + BTN_GAP), TAB_Y, BTN_W, TAB_H)


def button_rect(i):
    return pygame.Rect(BX + i * (BTN_W + BTN_GAP), BTN_Y, BTN_W, BTN_H)


def drag_origin(piece, pos):
    """Top-left pixel of the dragged piece for a mouse position."""
    return (pos[0] - piece["w"] * CELL / 2,
            pos[1] - piece["h"] * CELL / 2 - LIFT)


def drop_cell(piece, pos):
    px, py = drag_origin(piece, pos)
    return round((py - BY) / CELL), round((px - BX) / CELL)


def spawn_effects(fx, T, result):
    for (i, j), color in result["cleared"].items():
        fx.burst(BX + j * CELL + CELL // 2, BY + i * CELL + CELL // 2,
                 T["colors"][color], n=6)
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


def draw(surf, T, game, v):
    big, mid, small, tiny, micro = v["fonts"]
    colors = T["colors"]
    surf.fill(T["bg"])
    right = BX + SIZE * CELL

    # ---- mode tabs ----
    for i, (key, label) in enumerate(TABS):
        rect = tab_rect(i)
        active = key == v["mode"]
        hover = rect.collidepoint(v["mouse"])
        pygame.draw.rect(surf, T["cell"] if (active or hover) else T["slot"], rect,
                         border_radius=8)
        color = T["gold"] if active else (T["text"] if hover else T["dim"])
        img = micro.render(label, True, color)
        surf.blit(img, img.get_rect(center=rect.center))

    # ---- header ----
    surf.blit(small.render("SCORE", True, T["dim"]), (BX, 36))
    surf.blit(big.render(str(game.score), True, T["text"]), (BX, 54))
    best_img = small.render(f"BEST  {max(v['best'], game.score)}", True, T["dim"])
    surf.blit(best_img, best_img.get_rect(topright=(right, 38)))
    if game.combo >= 2:
        badge = mid.render(f"COMBO x{game.combo}", True, T["gold"])
        rect = badge.get_rect(topright=(right, 66))
        surf.blit(badge, rect)
        chances = max(0, 3 - game.since_clear)  # moves left before the combo resets
        for k in range(3):
            pygame.draw.circle(surf, T["gold"] if k < chances else T["cell"],
                               (rect.left - 14 - k * 14, rect.centery), 5)
    if v["mode"] == "time":
        secs = max(0, math.ceil(v["time_left"]))
        color = T["text"] if secs > 10 else (240, 100, 100)
        img = mid.render(f"{secs // 60}:{secs % 60:02d}", True, color)
        surf.blit(img, img.get_rect(center=(W // 2, 70)))
        pygame.draw.rect(surf, T["cell"], (BX, 108, SIZE * CELL, 8), border_radius=4)
        frac = max(0.0, min(1.0, v["time_left"] / TIME_START))
        if frac > 0:
            pygame.draw.rect(surf, color, (BX, 108, int(SIZE * CELL * frac), 8),
                             border_radius=4)

    # ---- board ----
    pygame.draw.rect(surf, T["board"], (BX - 6, BY - 6, SIZE * CELL + 12, SIZE * CELL + 12),
                     border_radius=12)
    for i in range(SIZE):
        for j in range(SIZE):
            x, y = BX + j * CELL, BY + i * CELL
            color_idx = game.board[i][j]
            if color_idx is None:
                pygame.draw.rect(surf, T["cell"], (x + 2, y + 2, CELL - 4, CELL - 4),
                                 border_radius=6)
            else:
                draw_cell(surf, x, y, CELL, colors[color_idx])

    # cleared cells flash white, then shrink away
    for a in v["anims"]:
        f = a["t"] / ANIM
        size = max(4, int(CELL * (1 - f * 0.9)))
        cx, cy = BX + a["j"] * CELL + CELL // 2, BY + a["i"] * CELL + CELL // 2
        color = (255, 255, 255) if f < 0.2 else colors[a["color"]]
        draw_cell(surf, cx - size // 2, cy - size // 2, size, color, int(255 * (1 - f)))

    dragging = v["dragging"]
    if dragging is not None and game.tray[dragging] is not None:
        piece = game.tray[dragging]
        r, c = drop_cell(piece, v["mouse"])
        if game.can_place(piece, r, c):
            rows, cols = game.lines_after(piece, r, c)
            glow = {(i, j) for i in rows for j in range(SIZE)}
            glow |= {(i, j) for j in cols for i in range(SIZE)}
            for i, j in glow:
                draw_cell(surf, BX + j * CELL, BY + i * CELL, CELL, (255, 255, 255), 90)
            for dr, dc in piece["cells"]:
                draw_cell(surf, BX + (c + dc) * CELL, BY + (r + dr) * CELL, CELL,
                          colors[piece["color"]], 120)

    # ---- tray ----
    if not v["over"] and game.stuck() and game.swaps_left > 0:
        img = tiny.render("No moves! Press S to swap", True, (240, 100, 100))
        surf.blit(img, img.get_rect(center=(W // 2, TRAY_Y - 10)))
    for i, piece in enumerate(game.tray):
        rect = slot_rect(i)
        pygame.draw.rect(surf, T["slot"], rect, border_radius=12)
        if piece is None or i == dragging:
            continue
        dim = not game.fits_anywhere(piece)
        x0 = rect.centerx - piece["w"] * TRAY_CELL / 2
        y0 = rect.centery - piece["h"] * TRAY_CELL / 2
        for dr, dc in piece["cells"]:
            draw_cell(surf, x0 + dc * TRAY_CELL, y0 + dr * TRAY_CELL, TRAY_CELL,
                      colors[piece["color"]], 70 if dim else 255)

    # ---- buttons ----
    can_undo = game.undos_left > 0 and game.history is not None and not v["timed_out"]
    buttons = [
        (f"Undo x{game.undos_left}", "U", can_undo),
        (f"Swap x{game.swaps_left}", "S", game.swaps_left > 0 and not v["over"]),
        ("Theme", "T", True),
        (f"Sound {'ON' if v['sound_on'] else 'OFF'}", "M", True),
    ]
    for i, (label, hint, enabled) in enumerate(buttons):
        rect = button_rect(i)
        hover = enabled and rect.collidepoint(v["mouse"])
        pygame.draw.rect(surf, T["cell"] if hover else T["slot"], rect, border_radius=10)
        img = tiny.render(label, True, T["text"] if enabled else T["dim"])
        surf.blit(img, img.get_rect(center=(rect.centerx, rect.y + 18)))
        img = micro.render(hint, True, T["dim"])
        surf.blit(img, img.get_rect(center=(rect.centerx, rect.y + 36)))

    # ---- piece in your hand, then effects ----
    if dragging is not None and game.tray[dragging] is not None:
        piece = game.tray[dragging]
        px, py = drag_origin(piece, v["mouse"])
        for dr, dc in piece["cells"]:
            draw_cell(surf, px + dc * CELL, py + dr * CELL, CELL, colors[piece["color"]])
    v["fx"].draw(surf)

    # ---- overlays ----
    if v["over"]:
        shade = pygame.Surface((W, H), pygame.SRCALPHA)
        shade.fill((*T["bg"], 215))
        surf.blit(shade, (0, 0))
        st = game.stats
        rows = [
            ("TIME UP" if v["timed_out"] else "NO MORE MOVES", big, (240, 100, 100), H // 2 - 130),
            (f"Score  {game.score}", mid, T["text"], H // 2 - 60),
            ("NEW BEST!" if v["new_best"] else f"Best  {max(v['best'], game.score)}",
             mid, T["gold"], H // 2 - 24),
            (f"Moves {st['moves']}    Lines {st['lines']}    Best combo x{st['best_combo']}",
             small, T["dim"], H // 2 + 20),
        ]
        if not v["timed_out"] and game.undos_left > 0 and game.history is not None:
            rows.append((f"Press U to undo your last move ({game.undos_left} left)",
                         small, T["text"], H // 2 + 64))
        rows.append(("Click or press R to play again", small, T["dim"], H // 2 + 108))
        rows.append(("1 / 2 / 3  switch mode        Esc  menu", small, T["dim"], H // 2 + 136))
        for text, font, color, y in rows:
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(W // 2, y)))
    elif v["paused"]:
        shade = pygame.Surface((W, H), pygame.SRCALPHA)
        shade.fill((*T["bg"], 215))
        surf.blit(shade, (0, 0))
        img = big.render("PAUSED", True, T["text"])
        surf.blit(img, img.get_rect(center=(W // 2, H // 2 - 20)))
        img = small.render("Press P to continue", True, T["dim"])
        surf.blit(img, img.get_rect(center=(W // 2, H // 2 + 30)))


def run(mode, snd):
    """Play one mode ('classic', 'time' or 'daily').

    Returns 'menu', 'quit', or the name of another mode to switch to.
    """
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Block Blast")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 64), pygame.font.Font(None, 34),
             pygame.font.Font(None, 24), pygame.font.Font(None, 21),
             pygame.font.Font(None, 18))
    canvas = pygame.Surface((W, H))

    theme_idx = int(scores.setting("theme", 0)) % len(THEMES)
    game = new_game(mode)
    fx = Particles()
    anims = []
    best = start_best = scores.best(best_key(mode))
    submitted = paused = timed_out = False
    dragging = None
    time_left = TIME_START
    shake_t = shake_dur = shake_mag = 0.0

    def restart():
        nonlocal game, fx, anims, best, start_best, submitted, paused, timed_out
        nonlocal dragging, time_left
        game, fx, anims = new_game(mode), Particles(), []
        best = start_best = scores.best(best_key(mode))
        submitted = paused = timed_out = False
        dragging = None
        time_left = TIME_START

    def leave(target):
        if game.score > 0:
            scores.submit(best_key(mode), game.score)
        return target

    def do_undo():
        nonlocal submitted, dragging
        if timed_out or not game.undo():
            return
        submitted, dragging = False, None
        anims.clear()
        snd.play("swap")

    def do_swap():
        nonlocal dragging
        if timed_out or paused or not game.swap():
            return
        dragging = None
        snd.play("swap")
        fx.popup("New pieces!", W // 2, TRAY_Y - 30, THEMES[theme_idx]["gold"], 32)

    def do_theme():
        nonlocal theme_idx
        theme_idx = (theme_idx + 1) % len(THEMES)
        scores.set_setting("theme", theme_idx)

    def do_sound():
        snd.enabled = not snd.enabled
        scores.set_setting("sound", snd.enabled)

    actions = {"undo": do_undo, "swap": do_swap, "theme": do_theme, "sound": do_sound}

    def on_result(result):
        nonlocal time_left, shake_t, shake_dur, shake_mag
        T = THEMES[theme_idx]
        spawn_effects(fx, T, result)
        for (i, j), color in result["cleared"].items():
            anims.append({"i": i, "j": j, "color": color, "t": 0.0})
        lines = result["lines"]
        if not lines:
            snd.play("place")
        else:
            snd.play(f"clear{min(lines, 4)}")
            if result["combo"] >= 2:
                snd.play("combo")
        if result["all_clear"]:
            snd.play("allclear")
        if mode == "time" and lines:
            bonus = TIME_PER_LINE * lines
            time_left = min(TIME_CAP, time_left + bonus)
            fx.popup(f"+{int(bonus)}s", W // 2, 84, T["text"], 32)
        if result["all_clear"] or lines >= 3:
            shake_t = shake_dur = 0.4
            shake_mag = 10
        elif lines == 2:
            shake_t = shake_dur = 0.25
            shake_mag = 5

    while True:
        dt = clock.tick(60) / 1000.0
        T = THEMES[theme_idx]
        mouse = pygame.mouse.get_pos()

        for event in pygame.event.get():
            over = game.game_over or timed_out
            if event.type == pygame.QUIT:
                return "quit"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return leave("menu")
                elif event.key in MODE_KEYS:
                    if MODE_KEYS[event.key] != mode:
                        return leave(MODE_KEYS[event.key])
                elif event.key == pygame.K_r:
                    restart()
                elif event.key == pygame.K_p and not over:
                    paused = not paused
                elif event.key == pygame.K_u:
                    do_undo()
                elif event.key == pygame.K_s:
                    do_swap()
                elif event.key == pygame.K_t:
                    do_theme()
                elif event.key == pygame.K_m:
                    do_sound()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                tab = [key for i, (key, _) in enumerate(TABS)
                       if tab_rect(i).collidepoint(event.pos)]
                hit = [name for i, name in enumerate(BUTTONS)
                       if button_rect(i).collidepoint(event.pos)]
                if tab:
                    if tab[0] != mode:
                        return leave(tab[0])
                elif hit:
                    actions[hit[0]]()
                elif over:
                    restart()
                elif not paused:
                    for i, piece in enumerate(game.tray):
                        if piece is not None and slot_rect(i).collidepoint(event.pos):
                            dragging = i
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if dragging is not None and not over and not paused:
                    piece = game.tray[dragging]
                    if piece is not None:
                        r, c = drop_cell(piece, event.pos)
                        result = game.place(dragging, r, c)
                        if result:
                            on_result(result)
                        elif event.pos[1] < TRAY_Y:
                            snd.play("error")
                dragging = None

        over = game.game_over or timed_out
        if mode == "time" and not over and not paused:
            time_left -= dt
            if time_left <= 0:
                time_left, timed_out, over = 0.0, True, True
        if over and not submitted:
            best = scores.submit(best_key(mode), game.score)
            submitted = True
            snd.play("gameover")

        fx.update(dt)
        for a in anims:
            a["t"] += dt
        anims[:] = [a for a in anims if a["t"] < ANIM]

        view = {"dragging": dragging, "mouse": mouse, "best": best, "mode": mode,
                "time_left": time_left, "timed_out": timed_out, "over": over,
                "paused": paused, "anims": anims, "fx": fx, "fonts": fonts,
                "sound_on": snd.enabled, "new_best": game.score > start_best}
        draw(canvas, T, game, view)

        ox = oy = 0
        if shake_t > 0:
            m = int(shake_mag * shake_t / shake_dur)
            if m > 0:
                ox, oy = random.randint(-m, m), random.randint(-m, m)
            shake_t -= dt
        screen.fill(T["bg"])
        screen.blit(canvas, (ox, oy))
        pygame.display.flip()
