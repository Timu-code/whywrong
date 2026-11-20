import sys


def fail(m):
    sys.stderr.write(m + "\n")
    sys.exit(1)

t = sys.stdin.read().strip().split("\n")
try:
    n = int(t[0])
    v = [int(x) for x in t[1:]]
except (ValueError, IndexError):
    fail("정수 형식 오류")
if not 1 <= n <= 49:
    fail(f"N 범위 위반: {n}")
if len(v) != n:
    fail(f"수 개수 {len(v)} != N {n}")
if any(not -1000 <= x <= 1000 for x in v):
    fail("값 범위 위반")
