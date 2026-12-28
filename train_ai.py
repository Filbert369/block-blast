"""Tune the AI's weights with a genetic algorithm.

    python3 train_ai.py --seconds 120

Each candidate is a list of weights. A generation plays some games with every
candidate, keeps the best ones, and breeds the next generation from them by
mixing and randomly nudging their weights. The best weights are saved to
ai_weights.json (the AI mode and the hint button load them), the progress is
saved to training_log.csv, and a graph is saved to ai_training.png if
matplotlib is installed.
"""
import argparse
import csv
import os
import random
import time

import ai

HERE = os.path.dirname(os.path.abspath(__file__))


def fitness(weights, seeds, max_moves, beam):
    total = 0
    for seed in seeds:
        score, _ = ai.play_game(weights, seed=seed, max_moves=max_moves, beam=beam)
        total += score
    return total / len(seeds)


def mutate(weights, rng, rate=0.4):
    return [x + rng.gauss(0, 0.25 * abs(x) + 0.2) if rng.random() < rate else x
            for x in weights]


def crossover(a, b, rng):
    return [x if rng.random() < 0.5 else y for x, y in zip(a, b)]


def evolve(pop_size=12, seconds=120, games=3, max_moves=150, beam=1,
           validation_games=6, seed=0, log=print):
    rng = random.Random(seed)
    base = list(ai.DEFAULT_WEIGHTS)
    pop = [base] + [mutate(base, rng, 1.0) for _ in range(pop_size - 1)]
    history = []
    start = time.time()
    gen = 0
    while True:
        gen += 1
        seeds = [rng.randrange(10 ** 6) for _ in range(games)]
        ranked = sorted(((fitness(w, seeds, max_moves, beam), w) for w in pop),
                        key=lambda t: -t[0])
        avg = sum(f for f, _ in ranked) / len(ranked)
        history.append((gen, ranked[0][0], avg))
        log(f"generation {gen:2d}   best {ranked[0][0]:8.1f}   average {avg:8.1f}")
        if time.time() - start > seconds:
            break
        elite = [w for _, w in ranked[:max(2, pop_size // 4)]]
        pop = list(elite)
        while len(pop) < pop_size:
            a, b = rng.sample(elite, 2) if len(elite) > 1 else (elite[0], elite[0])
            pop.append(mutate(crossover(a, b, rng), rng))

    # Scores change with the random pieces, so re-test the finalists on fresh games.
    seeds = [rng.randrange(10 ** 6) for _ in range(validation_games)]
    finalists = [w for _, w in ranked[:4]] + [base]
    scored = sorted(((fitness(w, seeds, max_moves, beam), w) for w in finalists),
                    key=lambda t: -t[0])
    default_score = fitness(base, seeds, max_moves, beam)
    return scored[0][1], scored[0][0], default_score, history


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--seconds", type=float, default=120, help="training time budget")
    p.add_argument("--pop", type=int, default=12, help="candidates per generation")
    p.add_argument("--games", type=int, default=3, help="games per candidate")
    p.add_argument("--moves", type=int, default=150, help="max moves per game")
    p.add_argument("--beam", type=int, default=1)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()

    weights, score, default_score, history = evolve(
        a.pop, a.seconds, a.games, a.moves, a.beam, seed=a.seed)
    print(f"\nDefault weights scored {default_score:.1f} on fresh games.")
    print(f"Tuned weights scored   {score:.1f}.")
    print(dict(zip(ai.WEIGHT_NAMES, [round(x, 2) for x in weights])))
    ai.save_weights(weights, score=round(score, 1), default_score=round(default_score, 1),
                    generations=len(history))
    print("Saved ai_weights.json")

    with open(os.path.join(HERE, "training_log.csv"), "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["generation", "best", "average"])
        writer.writerows(history)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        gens = [h[0] for h in history]
        plt.figure(figsize=(7, 4))
        plt.plot(gens, [h[1] for h in history], label="best candidate")
        plt.plot(gens, [h[2] for h in history], label="average")
        plt.xlabel("generation")
        plt.ylabel("score")
        plt.title("Block Blast AI: genetic algorithm training")
        plt.legend()
        plt.tight_layout()
        plt.savefig(os.path.join(HERE, "ai_training.png"), dpi=120)
        print("Saved ai_training.png")
    except ImportError:
        print("Install matplotlib (pip install matplotlib) to also get a graph.")


if __name__ == "__main__":
    main()
