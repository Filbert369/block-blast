"""Block Blast. Run this file to play: python3 main.py"""
import os

import pygame

import ai
import blast_ui
import display
import scores
from blast import DIFFICULTIES
from sound import Sound
from theme import THEMES

W, H = 480, 720
# key, name, one-line description, accent colour index
MODES = [
    ("classic", "CLASSIC", "Endless play", 4),
    ("time", "TIME ATTACK", "90 seconds", 0),
    ("daily", "DAILY", "Same pieces for all", 2),
    ("quest", "QUEST", "Collect the gems", 5),
    ("zen", "ZEN", "No game over", 3),
    ("ai", "WATCH THE AI", "Tuned by evolution", 6),
]


def cards():
    return [pygame.Rect(40 + (i % 2) * 204, 150 + (i // 2) * 118, 196, 108)
            for i in range(len(MODES))]


def pills():
    return [pygame.Rect(52 + i * 128, 540, 120, 34) for i in range(len(DIFFICULTIES))]


STATS_BUTTON = pygame.Rect(W // 2 - 100, 602, 200, 44)


def stats_screen(screen, canvas, T, difficulty):
    """Lifetime stats and best scores. Any key or click goes back."""
    clock = pygame.time.Clock()
    title = pygame.font.Font(None, 56)
    body = pygame.font.Font(None, 30)
    small = pygame.font.Font(None, 24)
    st = scores.stats()
    avg = st["score"] // st["games"] if st["games"] else 0
    totals = [("Games finished", st["games"]), ("Average score", avg),
              ("Lines cleared", st["lines"]), ("Moves made", st["moves"]),
              ("Best combo", f"x{st['best_combo']}"), ("Gems collected", st["gems"])]
    bests = [(name, scores.best(blast_ui.best_key(key, difficulty)))
             for key, name in (("classic", "Classic"), ("time", "Time Attack"),
                               ("daily", "Daily (today)"), ("quest", "Quest"),
                               ("zen", "Zen"), ("ai", "The AI"))]
    while True:
        clock.tick(30)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                return None
        canvas.fill(T["bg"])
        img = title.render("YOUR STATS", True, T["text"])
        canvas.blit(img, img.get_rect(center=(W // 2, 60)))
        y = 120
        for label, value in totals:
            canvas.blit(body.render(label, True, T["dim"]), (60, y))
            img = body.render(str(value), True, T["text"])
            canvas.blit(img, img.get_rect(topright=(W - 60, y)))
            y += 34
        y += 14
        canvas.blit(body.render(f"Best scores  ({difficulty} difficulty)", True, T["gold"]),
                    (60, y))
        y += 38
        for label, value in bests:
            canvas.blit(small.render(label, True, T["dim"]), (60, y))
            img = small.render(str(value), True, T["text"])
            canvas.blit(img, img.get_rect(topright=(W - 60, y)))
            y += 28
        img = small.render("Press any key or click to go back", True, T["dim"])
        canvas.blit(img, img.get_rect(center=(W // 2, H - 40)))
        display.present(screen, canvas, T["bg"])
        pygame.display.flip()


def menu(snd):
    """Show the menu. Returns the chosen mode, or None to quit."""
    screen = display.open_window(W, H, "Block Blast")
    canvas = pygame.Surface((W, H))
    clock = pygame.time.Clock()
    title = pygame.font.Font(None, 84)
    head = pygame.font.Font(None, 30)
    small = pygame.font.Font(None, 22)
    mid = pygame.font.Font(None, 26)
    theme_idx = int(scores.setting("theme", 0)) % len(THEMES)
    difficulty = scores.setting("difficulty", "normal")
    if difficulty not in DIFFICULTIES:
        difficulty = "normal"
    levels = list(DIFFICULTIES)
    tuned = os.path.exists(ai.WEIGHTS_PATH)
    card_rects, pill_rects = cards(), pills()

    def set_difficulty(d):
        nonlocal difficulty
        difficulty = d
        scores.set_setting("difficulty", d)

    while True:
        clock.tick(60)
        T = THEMES[theme_idx]
        mouse = display.to_logical(pygame.mouse.get_pos())
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                k = event.key
                if k == pygame.K_ESCAPE:
                    return None
                if pygame.K_1 <= k <= pygame.K_6:
                    return MODES[k - pygame.K_1][0]
                if k == pygame.K_d:
                    set_difficulty(levels[(levels.index(difficulty) + 1) % len(levels)])
                elif k == pygame.K_t:
                    theme_idx = (theme_idx + 1) % len(THEMES)
                    scores.set_setting("theme", theme_idx)
                elif k == pygame.K_m:
                    snd.enabled = not snd.enabled
                    scores.set_setting("sound", snd.enabled)
                elif k == pygame.K_s:
                    if stats_screen(screen, canvas, T, difficulty) == "quit":
                        return None
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = display.to_logical(event.pos)
                for rect, mode in zip(card_rects, MODES):
                    if rect.collidepoint(pos):
                        return mode[0]
                for rect, level in zip(pill_rects, levels):
                    if rect.collidepoint(pos):
                        set_difficulty(level)
                if STATS_BUTTON.collidepoint(pos):
                    if stats_screen(screen, canvas, T, difficulty) == "quit":
                        return None

        canvas.fill(T["bg"])
        for k, word in enumerate(("BLOCK", "BLAST")):
            img = title.render(word, True, T["colors"][(k * 3 + 1) % 7])
            canvas.blit(img, img.get_rect(center=(W // 2, 52 + k * 52)))
        for i, (rect, (key, name, blurb, color)) in enumerate(zip(card_rects, MODES)):
            pygame.draw.rect(canvas, T["cell"] if rect.collidepoint(mouse) else T["board"],
                             rect, border_radius=14)
            accent = T["colors"][color]
            pygame.draw.rect(canvas, accent, (rect.x, rect.y + 14, 5, rect.h - 28),
                             border_radius=3)
            canvas.blit(head.render(f"{i + 1}  {name}", True, T["text"]),
                        (rect.x + 18, rect.y + 12))
            if key == "ai":
                blurb = "Tuned by evolution" if tuned else "Hand-tuned AI"
            canvas.blit(small.render(blurb, True, T["dim"]), (rect.x + 18, rect.y + 44))
            bkey = blast_ui.best_key(key, difficulty)
            if key in blast_ui.SAVEABLE and scores.load_game(bkey):
                line, lcolor = "Resume game", T["gold"]
            else:
                line, lcolor = f"Best: {scores.best(bkey)}", accent
            canvas.blit(small.render(line, True, lcolor), (rect.x + 18, rect.y + 76))

        canvas.blit(mid.render("Difficulty", True, T["dim"]), (52, 512))
        note = small.render("Classic, Time Attack, Quest", True, T["dim"])
        canvas.blit(note, note.get_rect(topright=(W - 52, 514)))
        for rect, level in zip(pill_rects, levels):
            on = level == difficulty
            hover = rect.collidepoint(mouse)
            pygame.draw.rect(canvas, T["cell"] if (on or hover) else T["board"], rect,
                             border_radius=10)
            img = mid.render(level.capitalize(), True, T["gold"] if on else T["dim"])
            canvas.blit(img, img.get_rect(center=rect.center))

        hover = STATS_BUTTON.collidepoint(mouse)
        pygame.draw.rect(canvas, T["cell"] if hover else T["board"], STATS_BUTTON,
                         border_radius=12)
        img = mid.render("Your stats  (S)", True, T["text"])
        canvas.blit(img, img.get_rect(center=STATS_BUTTON.center))

        hint = (f"D difficulty   T theme ({T['name']})   "
                f"M sound {'on' if snd.enabled else 'off'}   Esc quit")
        img = small.render(hint, True, T["dim"])
        canvas.blit(img, img.get_rect(center=(W // 2, H - 28)))
        display.present(screen, canvas, T["bg"])
        pygame.display.flip()


def main():
    pygame.init()
    snd = Sound(bool(scores.setting("sound", True)))
    mode = menu(snd)
    while mode is not None:
        result = blast_ui.run(mode, snd)
        if result == "quit":
            break
        mode = menu(snd) if result == "menu" else result  # result may be another mode
    pygame.quit()


if __name__ == "__main__":
    main()
