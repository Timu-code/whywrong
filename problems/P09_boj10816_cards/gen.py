import argparse
import random

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--mode", choices=["random", "small", "max"], default="random")
ap.add_argument("--max_n", type=int, default=20)
a = ap.parse_args()
r = random.Random(a.seed)
if a.mode == "random":
    n = r.randint(1, max(1, a.max_n))
    m = r.randint(1, max(1, a.max_n))
    span = r.choice([5, 100, 10**7])
elif a.mode == "small":
    n = r.randint(1, max(1, a.max_n))
    m = r.randint(1, max(1, a.max_n))
    span = 3
else:
    n = m = 200000
    span = 10**7
cards = [r.randint(-span, span) for _ in range(n)]
qs = [r.choice(cards) if r.random() < 0.5 else r.randint(-span, span) for _ in range(m)]
print(n)
print(*cards)
print(m)
print(*qs)
