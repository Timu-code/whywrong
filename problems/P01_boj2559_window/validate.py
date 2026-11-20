import sys


def fail(m):
    sys.stderr.write(m + "\n")
    sys.exit(1)


lines = sys.stdin.read().strip().split("\n")
if len(lines) != 2:
    fail(f"줄 수 {len(lines)} != 2")
try:
    n, k = map(int, lines[0].split())
    a = list(map(int, lines[1].split()))
except ValueError:
    fail("첫 줄은 정수 2개, 둘째 줄은 정수여야 함")
if not 2 <= n <= 100000:
    fail(f"N 범위 위반: {n}")
if not 1 <= k <= n:
    fail(f"K 범위 위반: {k}")
if len(a) != n:
    fail(f"값 개수 {len(a)} != N {n}")
if any(not -100 <= x <= 100 for x in a):
    fail("값 범위 위반")
