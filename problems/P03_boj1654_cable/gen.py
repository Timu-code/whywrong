import argparse
import random

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--mode", choices=["random", "small", "max"], default="random")
ap.add_argument("--max_n", type=int, default=20)
a = ap.parse_args()
r = random.Random(a.seed)
LMAX = 2**31 - 1
if a.mode == "random":
    k = r.randint(1, max(1, min(a.max_n, 10000)))
    lens = [r.randint(1, r.choice([100, 10**4, LMAX])) for _ in range(k)]
elif a.mode == "small":
    k = r.randint(1, max(1, a.max_n))
    lens = [r.randint(1, 12) for _ in range(k)]
else:
    k = 10000
    lens = [r.randint(1, LMAX) for _ in range(k)]
total = sum(lens)
n = r.randint(k, max(k, min(1000000, total)))
n = min(n, total, 1000000)
n = max(n, k) if total >= k else total
print(k, n)
print("\n".join(map(str, lens)))
