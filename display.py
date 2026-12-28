"""Window handling: a resizable window that scales the game to fit the screen."""
import pygame

_state = {"scale": None, "tf": (1.0, 0, 0)}
TALLEST = 780   # the tallest screen we draw, used to pick a starting size
WIDEST = 480


def open_window(w, h, title):
    """Open (or resize) the window. It starts small enough to fit your screen."""
    pygame.display.set_caption(title)
    if _state["scale"] is None:
        try:
            dw, dh = pygame.display.get_desktop_sizes()[0]
        except (pygame.error, IndexError, AttributeError):
            dw, dh = 1440, 900
        _state["scale"] = max(0.5, min(1.0, (dh - 150) / TALLEST, (dw - 80) / WIDEST))
    s = _state["scale"]
    return pygame.display.set_mode((int(w * s), int(h * s)), pygame.RESIZABLE)


def present(screen, canvas, bg, shake=(0, 0)):
    """Draw the fixed-size canvas onto the window, scaled to fit and centered."""
    sw, sh = screen.get_size()
    cw, ch = canvas.get_size()
    s = min(sw / cw, sh / ch)
    _state["scale"] = s
    tw, th = max(1, int(cw * s)), max(1, int(ch * s))
    img = canvas if (tw, th) == (cw, ch) else pygame.transform.smoothscale(canvas, (tw, th))
    ox, oy = (sw - tw) // 2, (sh - th) // 2
    screen.fill(bg)
    screen.blit(img, (ox + int(shake[0] * s), oy + int(shake[1] * s)))
    _state["tf"] = (s, ox, oy)


def to_logical(pos):
    """Convert a window pixel position into canvas coordinates."""
    s, ox, oy = _state["tf"]
    return ((pos[0] - ox) / s, (pos[1] - oy) / s)
