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
if not 1 <= n <= 300:
    fail(f"n 범위 위반: {n}")
if len(v) != n or any(not 1 <= x <= 10000 for x in v):
    fail("점수 개수 또는 범위 위반")
