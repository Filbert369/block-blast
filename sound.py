"""Tiny synthesized sound effects (no audio files needed). Fails quietly if there is no audio."""
import array
import math

import pygame


class Sound:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.sounds = {}
        self.rate = 22050
        try:
            pygame.mixer.quit()
            pygame.mixer.init(frequency=22050, size=-16, channels=1)
            init = pygame.mixer.get_init()
        except pygame.error:
            return
        if not init or init[1] != -16 or init[2] != 1:
            return
        self.rate = init[0]
        self._build()

    def _tone(self, notes, volume=0.3):
        samples = array.array("h")
        attack = max(1, int(0.005 * self.rate))
        for freq, dur in notes:
            n = int(self.rate * dur)
            for i in range(n):
                env = (1 - i / n) ** 1.5 * min(1.0, i / attack)
                samples.append(int(32767 * volume * env *
                                   math.sin(2 * math.pi * freq * i / self.rate)))
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def _build(self):
        s = self.sounds
        s["place"] = self._tone([(330, 0.05)], 0.25)
        for k in range(1, 5):
            base = 440 * (1.122 ** (k - 1))
            s[f"clear{k}"] = self._tone([(base, 0.07), (base * 1.26, 0.07),
                                         (base * 1.5, 0.12)], 0.3)
        s["combo"] = self._tone([(880, 0.06), (1175, 0.12)], 0.22)
        s["allclear"] = self._tone([(523, 0.09), (659, 0.09), (784, 0.09), (1047, 0.25)], 0.3)
        s["swap"] = self._tone([(600, 0.05), (450, 0.07)], 0.25)
        s["error"] = self._tone([(130, 0.1)], 0.3)
        s["gameover"] = self._tone([(330, 0.15), (262, 0.15), (196, 0.35)], 0.3)
        s["bomb"] = self._tone([(120, 0.08), (90, 0.1), (60, 0.25)], 0.4)
        s["levelup"] = self._tone([(523, 0.08), (659, 0.08), (784, 0.08),
                                   (1047, 0.08), (1319, 0.25)], 0.3)

    def play(self, name):
        if self.enabled and name in self.sounds:
            self.sounds[name].play()
