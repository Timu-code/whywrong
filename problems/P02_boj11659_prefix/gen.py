import argparse
import random

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--mode", choices=["random", "small", "max"], default="random")
ap.add_argument("--max_n", type=int, default=30)
a = ap.parse_args()
r = random.Random(a.seed)
if a.mode == "max":
    n, m = 100000, 100000
    vals = [r.randint(1, 1000) for _ in range(n)]
else:
    n = r.randint(1, max(1, a.max_n))
    m = r.randint(1, max(1, a.max_n))
    hi = 1000 if a.mode == "random" else 3
    vals = [r.randint(1, hi) for _ in range(n)]
lines = [f"{n} {m}", " ".join(map(str, vals))]
for _ in range(m):
    if a.mode == "max":
        i, j = r.randint(1, 10), r.randint(n - 10, n)   # 긴 구간 위주 (느린 풀이가 드러나게)
    elif a.mode == "small":
        i = r.choice([1, r.randint(1, n)])       # 경계값(1, N, i=j)을 자주
        j = r.choice([i, n, r.randint(i, n)])
    else:
        i = r.randint(1, n)                      # random: 균일
        j = r.randint(i, n)
    lines.append(f"{i} {j}")
print("\n".join(lines))
