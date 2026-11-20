import sys


def fail(m):
    sys.stderr.write(m + "\n")
    sys.exit(1)

t = sys.stdin.read().strip().split("\n")
try:
    n, m = map(int, t[0].split())
    edges = [tuple(map(int, x.split())) for x in t[1:]]
except (ValueError, IndexError):
    fail("정수 형식 오류")
if not (1 <= n <= 1000 and 0 <= m <= n * (n - 1) // 2):
    fail(f"N, M 범위 위반: {n} {m}")
if len(edges) != m:
    fail(f"간선 줄 수 {len(edges)} != M {m}")
seen = set()
for e in edges:
    if len(e) != 2:
        fail(f"간선 형식 오류: {e}")
    u, v = e
    if not (1 <= u <= n and 1 <= v <= n) or u == v:
        fail(f"간선 범위 위반 또는 자기 자신: {e}")
    key = (min(u, v), max(u, v))
    if key in seen:
        fail(f"중복 간선: {e}")
    seen.add(key)
