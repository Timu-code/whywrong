import argparse
import random

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--mode", choices=["random", "small", "max"], default="random")
ap.add_argument("--max_n", type=int, default=20)
a = ap.parse_args()
r = random.Random(a.seed)
def board(n, m, noise):
    first = r.choice("WB")
    rows = []
    for i in range(n):
        row = []
        for j in range(m):
            c = first if (i + j) % 2 == 0 else ("B" if first == "W" else "W")
            if r.random() < noise:
                c = "B" if c == "W" else "W"
            row.append(c)
        rows.append("".join(row))
    return rows


if a.mode == "random":
    n, m = r.randint(8, max(8, min(a.max_n, 50))), r.randint(8, max(8, min(a.max_n, 50)))
    rows = board(n, m, r.choice([0.05, 0.3, 0.5]))
elif a.mode == "small":
    n, m = r.randint(8, max(8, a.max_n)), r.randint(8, max(8, a.max_n))
    rows = board(n, m, r.choice([0.0, 0.05, 0.1]))
else:
    n, m = 50, 50
    rows = board(n, m, 0.5)
print(n, m)
print("\n".join(rows))
