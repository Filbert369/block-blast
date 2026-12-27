"""Block Blast. Run this file to play: python3 main.py"""
import datetime

import pygame

import blast_ui
import scores
from sound import Sound
from theme import THEMES

W, H = 480, 720
MODES = [
    ("classic", "CLASSIC", "Endless. Clear lines and chain combos.", 4),
    ("time", "TIME ATTACK", "90 seconds. Every line you clear adds time.", 0),
    ("daily", "DAILY CHALLENGE", "Same pieces for everyone today.", 2),
]


def menu(snd):
    """Show the menu. Returns the chosen mode, or None to quit."""
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Block Blast")
    clock = pygame.time.Clock()
    title = pygame.font.Font(None, 84)
    head = pygame.font.Font(None, 40)
    small = pygame.font.Font(None, 26)
    cards = [pygame.Rect(40, 190 + i * 150, W - 80, 128) for i in range(len(MODES))]
    theme_idx = int(scores.setting("theme", 0)) % len(THEMES)
    today = datetime.date.today().strftime("%d %b %Y")

    while True:
        clock.tick(60)
        T = THEMES[theme_idx]
        mouse = pygame.mouse.get_pos()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
                if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    return MODES[event.key - pygame.K_1][0]
                if event.key == pygame.K_t:
                    theme_idx = (theme_idx + 1) % len(THEMES)
                    scores.set_setting("theme", theme_idx)
                if event.key == pygame.K_m:
                    snd.enabled = not snd.enabled
                    scores.set_setting("sound", snd.enabled)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for rect, mode in zip(cards, MODES):
                    if rect.collidepoint(event.pos):
                        return mode[0]

        screen.fill(T["bg"])
        for k, word in enumerate(("BLOCK", "BLAST")):
            img = title.render(word, True, T["colors"][(k * 3 + 1) % 7])
            screen.blit(img, img.get_rect(center=(W // 2, 70 + k * 64)))
        for i, (rect, (key, name, blurb, color)) in enumerate(zip(cards, MODES)):
            hover = rect.collidepoint(mouse)
            pygame.draw.rect(screen, T["cell"] if hover else T["board"], rect, border_radius=16)
            accent = T["colors"][color]
            pygame.draw.rect(screen, accent, (rect.x, rect.y + 18, 6, rect.h - 36),
                             border_radius=3)
            screen.blit(head.render(f"{i + 1}   {name}", True, T["text"]),
                        (rect.x + 28, rect.y + 18))
            screen.blit(small.render(blurb, True, T["dim"]), (rect.x + 28, rect.y + 58))
            best = scores.best(blast_ui.best_key(key))
            label = f"Today ({today}) best: {best}" if key == "daily" else f"Best: {best}"
            screen.blit(small.render(label, True, accent), (rect.x + 28, rect.y + 90))

        hint = f"T theme ({T['name']})    M sound {'on' if snd.enabled else 'off'}    Esc quit"
        img = small.render(hint, True, T["dim"])
        screen.blit(img, img.get_rect(center=(W // 2, H - 40)))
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
