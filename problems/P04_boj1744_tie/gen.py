import argparse
import random

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--mode", choices=["random", "small", "max"], default="random")
ap.add_argument("--max_n", type=int, default=20)
a = ap.parse_args()
r = random.Random(a.seed)
if a.mode == "random":
    n = r.randint(1, max(1, min(a.max_n, 49)))
    vals = [r.choice([r.randint(-1000, 1000), r.randint(-2, 2)]) for _ in range(n)]
elif a.mode == "small":
    n = r.randint(1, max(1, a.max_n))
    vals = [r.randint(-3, 3) for _ in range(n)]
else:
    n = 49
    vals = [r.choice([-1000, 1000, 0, 1, -1]) for _ in range(n)]
print(n)
print("\n".join(map(str, vals)))
