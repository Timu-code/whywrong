import argparse
import random

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--mode", choices=["random", "small", "max"], default="random")
ap.add_argument("--max_n", type=int, default=20)
a = ap.parse_args()
r = random.Random(a.seed)
if a.mode == "random":
    n = r.choice([1, 2, 3, r.randint(1, max(1, min(a.max_n, 300)))])
    vals = [r.randint(1, 10000) for _ in range(n)]
elif a.mode == "small":
    n = r.randint(1, max(1, a.max_n))
    vals = [r.randint(1, 5) for _ in range(n)]
else:
    n = 300
    vals = [r.randint(1, 10000) for _ in range(n)]
print(n)
print("\n".join(map(str, vals)))
