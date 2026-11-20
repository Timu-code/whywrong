import argparse
import random

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--mode", choices=["random", "small", "max"], default="random")
ap.add_argument("--max_n", type=int, default=20)
a = ap.parse_args()
r = random.Random(a.seed)
if a.mode == "random":
    n = r.randint(1, max(1, min(a.max_n, 100)))
    k = r.randint(1, 1000)
    items = [(r.randint(1, k + 50), r.randint(0, 1000)) for _ in range(n)]
elif a.mode == "small":
    n = r.randint(1, max(1, a.max_n))
    k = r.randint(1, 15)
    items = [(r.randint(1, 10), r.randint(0, 10)) for _ in range(n)]
else:
    n, k = 100, 20000
    items = [(r.randint(1, 2000), r.randint(0, 1000)) for _ in range(n)]
print(n, k)
print("\n".join(f"{w} {v}" for w, v in items))
