"""Small particle and floating-text effects."""
import math
import random

import pygame


class Particles:
    def __init__(self):
        self.items = []
        self.texts = []
        self._fonts = {}

    def _font(self, size):
        if size not in self._fonts:
            self._fonts[size] = pygame.font.Font(None, size)
        return self._fonts[size]

    def burst(self, x, y, color, n=8, speed=200):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            s = random.uniform(0.3, 1.0) * speed
            self.items.append({
                "x": x, "y": y,
                "vx": math.cos(a) * s, "vy": math.sin(a) * s - 80,
                "t": 0.0, "life": random.uniform(0.4, 0.9),
                "color": color, "size": random.randint(4, 8),
            })

    def popup(self, text, x, y, color=(255, 255, 255), size=40):
        self.texts.append({"text": text, "x": x, "y": y, "t": 0.0,
                           "life": 1.1, "color": color, "size": size})

    def update(self, dt):
        for p in self.items:
            p["t"] += dt
            p["vy"] += 600 * dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
        self.items = [p for p in self.items if p["t"] < p["life"]]
        for t in self.texts:
            t["t"] += dt
            t["y"] -= 35 * dt
        self.texts = [t for t in self.texts if t["t"] < t["life"]]

    def draw(self, surface):
        for p in self.items:
            frac = 1 - p["t"] / p["life"]
            size = max(1, int(p["size"] * frac))
            pygame.draw.rect(surface, p["color"], (int(p["x"]), int(p["y"]), size, size))
        for t in self.texts:
            frac = 1 - t["t"] / t["life"]
            img = self._font(t["size"]).render(t["text"], True, t["color"])
            img.set_alpha(int(255 * min(1.0, frac * 2.5)))
            surface.blit(img, img.get_rect(center=(int(t["x"]), int(t["y"]))))
