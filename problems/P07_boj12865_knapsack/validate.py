import sys


def fail(m):
    sys.stderr.write(m + "\n")
    sys.exit(1)

t = sys.stdin.read().strip().split("\n")
try:
    n, k = map(int, t[0].split())
    items = [tuple(map(int, x.split())) for x in t[1:]]
except (ValueError, IndexError):
    fail("정수 형식 오류")
if not (1 <= n <= 100 and 1 <= k <= 100000):
    fail(f"N, K 범위 위반: {n} {k}")
if len(items) != n:
    fail(f"물건 줄 수 {len(items)} != N {n}")
for it in items:
    if len(it) != 2 or not (1 <= it[0] <= 100000 and 0 <= it[1] <= 1000):
        fail(f"물건 형식 또는 범위 위반: {it}")
