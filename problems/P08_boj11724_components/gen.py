import argparse
import random

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--mode", choices=["random", "small", "max"], default="random")
ap.add_argument("--max_n", type=int, default=20)
a = ap.parse_args()
r = random.Random(a.seed)
def random_edges(n, m):
    all_e = [(u, v) for u in range(1, n + 1) for v in range(u + 1, n + 1)]
    r.shuffle(all_e)
    return [(v, u) if r.random() < 0.5 else (u, v) for u, v in all_e[:m]]


if a.mode == "random":
    n = r.randint(1, max(1, min(a.max_n, 1000)))
    m = r.randint(0, min(n * (n - 1) // 2, 2 * n))
    edges = random_edges(n, m)
elif a.mode == "small":
    n = r.randint(1, max(1, a.max_n))
    m = r.randint(0, n * (n - 1) // 2)
    edges = random_edges(n, m)
else:
    n = 1000
    if r.random() < 0.5:
        edges = [(i, i + 1) for i in range(1, n)]      # 1-2-3-...-1000 긴 경로 (재귀 깊이 확인)
    else:
        edges = []
        seen = set()
        while len(edges) < 3000:
            u, v = r.randint(1, n), r.randint(1, n)
            if u != v and (min(u, v), max(u, v)) not in seen:
                seen.add((min(u, v), max(u, v)))
                edges.append((u, v))
    m = len(edges)
print(n, m)
for u, v in edges:
    print(u, v)
