# Block Blast (Python + pygame)

![tests](https://github.com/Filbert369/block-blast/actions/workflows/tests.yml/badge.svg)

A Block Blast style puzzle game with six modes, power-ups, three difficulty levels,
animations, sound effects, themes, saved games and stats. It also has an AI player
whose strategy was tuned with a genetic algorithm.

The rules are in `blast.py` with no graphics code, and `blast_ui.py` draws them, so the
logic is easy to test and a bot can play it.

## Run it

```bash
pip install -r requirements.txt
python3 main.py
```

Needs Python 3.10 or newer. `pygame-ce` is used because plain `pygame` has no ready-made
build for the newest Python versions on Mac. The code is the same (`import pygame`).
The window is resizable and starts at a size that fits your screen.

## How to play

Drag one of the three pieces from the tray onto the 8x8 board and let go. There is no
gravity and no rotation. Fill a whole row or column to clear it. The lines you are about
to clear glow while you drag, and a piece dropped in an illegal spot slides back.

- **Combos:** clear lines on back-to-back moves to build a multiplier. Three moves
  without a clear and it resets. The dots next to the combo badge show how many moves
  you have left.
- **Clear several lines at once** for much bigger scores. Clearing the whole board is an
  ALL CLEAR (+100).
- **Pieces get harder** the longer you play. On a crowded board the game deals you pieces
  you can actually place.
- The game ends when none of your pieces fit and you have no swaps left.

## Modes

| Mode | What it is |
|---|---|
| Classic | Endless play |
| Time Attack | 90 seconds, every cleared line adds 2 seconds |
| Daily | Everyone gets the same pieces today, with a separate best score per day |
| Quest | Levels with gems hidden in the starting blocks. Clear the lines through them to collect every gem and move up a level. |
| Zen | No game over. Power-ups are free and unlimited. |
| Watch the AI | The computer plays. Up / Down changes its speed. |

Easy, Normal and Hard (press D in the menu) change how many undos and swaps you start
with, how fast pieces get hard, and how kind the piece dealing is.

## Power-ups

- **Swap (S):** throw away the tray and deal three new pieces. Earn more from an ALL CLEAR
  or a combo of x4.
- **Undo (U):** take back your last move. It can even rescue a finished game.
- **Bomb (B):** blast a 3x3 area. Earned by clearing 3 or more lines at once, or a
  combo of x6. Click a block to detonate.
- **Hint (H):** the AI shows you a good move.

## Controls

| Input | Action |
|---|---|
| Mouse drag | Place a piece |
| 1 to 6 | Switch mode at any time (or click the tabs along the top) |
| U / S / B / H | Undo / Swap / Bomb / Hint |
| T | Change theme (Midnight, Neon, Sunset) |
| M | Sound on or off |
| P | Pause |
| R | Restart |
| Esc | Back to the menu |

Your best scores (per mode and difficulty), lifetime stats and settings are saved in
`highscores.json`. A game in progress is saved when you leave and offered again next time
(Classic, Daily, Quest and Zen).

## The AI

`ai.py` plays Block Blast. The board is one 64-bit number, so it can try thousands of
placements per second. For every tray it looks ahead through all three pieces and scores
each resulting board with a weighted sum of five features: lines cleared, filled cells,
isolated holes, edge roughness, and almost-full lines.

`train_ai.py` tunes those five weights with a **genetic algorithm**: each generation plays
games with a population of candidate weights, keeps the best, and breeds the next
generation by mixing and randomly nudging them.

```bash
python3 train_ai.py --seconds 120
```

![AI training](ai_training.png)

On fresh games the tuned weights score about 14,000 points, against about 4,500 for the
hand-picked starting weights. The result is saved in `ai_weights.json`, which the AI mode
and the Hint button load. (A graph is drawn if matplotlib is installed.)

## Files

| File | What it does |
|---|---|
| `main.py` | Start menu and stats screen |
| `blast.py` | Game rules (board, pieces, scoring, undo, swap, bomb, quest, saving) |
| `blast_ui.py` | Game screen, dragging, animations, modes |
| `ai.py`, `train_ai.py` | The AI player and its genetic algorithm trainer |
| `display.py` | Resizable window that scales the game |
| `fx.py`, `sound.py`, `theme.py` | Particles, synthesized sound effects, colour themes |
| `scores.py` | Best scores, stats, settings and saved games |
| `tests/` | Unit tests for the rules, the AI, scores and the screen logic |
| `.github/workflows/tests.yml` | Runs the tests on GitHub for every push |

## Tests

```bash
python3 -m unittest discover tests
```

## Ideas for next steps

- Train the AI with reinforcement learning and compare it with the genetic algorithm
- Hand-gesture controls with OpenCV and MediaPipe
- An online leaderboard for the daily challenge

## License

MIT, see `LICENSE`.
