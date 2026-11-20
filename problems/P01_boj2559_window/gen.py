import argparse
import random

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--mode", choices=["random", "small", "max"], default="random")
ap.add_argument("--max_n", type=int, default=30)
a = ap.parse_args()
r = random.Random(a.seed)
if a.mode == "random":
    n = r.randint(2, max(2, min(a.max_n, 100000)))
    vals = [r.randint(-100, 100) for _ in range(n)]
elif a.mode == "small":
    n = r.randint(2, max(2, a.max_n))
    vals = [r.randint(-3, 3) for _ in range(n)]
else:
    n = 100000
    vals = [r.choice([-100, 100, r.randint(-100, 100)]) for _ in range(n)]
k = r.choice([1, n, r.randint(1, n)]) if a.mode != "max" else r.randint(n // 4, n // 2)
print(n, k)
print(*vals)
