import argparse
import random

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--mode", choices=["random", "small", "max"], default="random")
ap.add_argument("--max_n", type=int, default=20)
a = ap.parse_args()
r = random.Random(a.seed)
if a.mode == "max":
    t = 100
else:
    t = r.randint(1, 3)
lines = [str(t)]
for _ in range(t):
    if a.mode == "random":
        n = r.randint(1, max(1, min(a.max_n, 100)))
        hi = r.choice([3, 9])
    elif a.mode == "small":
        n = r.randint(1, max(1, a.max_n))
        hi = 3
    else:
        n, hi = 100, 9
    m = r.randint(0, n - 1)
    lines.append(f"{n} {m}")
    lines.append(" ".join(str(r.randint(1, hi)) for _ in range(n)))
print("\n".join(lines))
