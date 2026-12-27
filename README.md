# Block Blast (Python + pygame)

A Block Blast style puzzle game with three modes, power-ups, combos, sound
effects and themes. The rules are in `blast.py` with no graphics code, and
`blast_ui.py` draws them, so the logic is easy to test and a bot can play it later.

## Run it

```bash
pip install -r requirements.txt
python3 main.py
```

`pygame-ce` is used because plain `pygame` has no ready-made build for the newest
Python versions on Mac. The code is the same (`import pygame`).

## How to play

Drag one of the three pieces from the tray onto the 8x8 board and let go. There is
no gravity and no rotation. Fill a whole row or column to clear it. The lines you
are about to clear glow while you drag.

- **Combos:** clear lines on back-to-back moves to build a multiplier. Three moves
  without a clear and it resets. The dots next to the combo badge show how many
  moves you have left.
- **Clear several lines at once** for much bigger scores. Clearing the whole board
  is an ALL CLEAR (+100).
- **Pieces get harder** the longer you play. On a crowded board the game deals you
  pieces you can actually place.
- The game ends when none of your pieces fit and you have no swaps left.

## Modes

| Mode | What it is |
|---|---|
| Classic | Endless play |
| Time Attack | 90 seconds, every cleared line adds 2 seconds |
| Daily Challenge | Everyone gets the same pieces today, with a separate best score per day |

## Power-ups

- **Swap (S):** throw away the tray and deal three new pieces. You start with 1 and
  earn more from an ALL CLEAR or a combo of x4 (max 3). If you're stuck, a swap can
  save the run.
- **Undo (U):** take back your last move, twice per game. It can even rescue a
  finished game.

## Controls

| Input | Action |
|---|---|
| Mouse drag | Place a piece |
| U / S | Undo / Swap |
| T | Change theme (Midnight, Neon, Sunset) |
| M | Sound on or off |
| P | Pause |
| R | Restart |
| 1 / 2 / 3 | Switch to Classic / Time Attack / Daily at any time |
| Esc | Back to the menu |

You can also click the tabs along the top of the game screen to switch mode or go
back to the menu. Your score is saved when you leave.

Your best scores and settings are saved in `highscores.json`.

## Files

| File | What it does |
|---|---|
| `main.py` | Start menu |
| `blast.py` | Game rules (board, pieces, scoring, undo, swap) |
| `blast_ui.py` | Game screen, dragging, animations, screen shake |
| `fx.py` | Particles and floating text |
| `sound.py` | Synthesized sound effects (no audio files) |
| `theme.py` | Colour themes |
| `scores.py` | Best scores and settings |
| `tests/` | Unit tests |

## Tests

```bash
python3 -m unittest discover tests
```

## Ideas for next steps

- An AI player: score every possible placement (holes, bumpiness, lines cleared)
  and compare it with human scores, then tune it with a genetic algorithm
- Hand-gesture controls with OpenCV and MediaPipe
- A hint button that highlights the best move
- Online leaderboard for the daily challenge

## License

MIT, see `LICENSE`.
