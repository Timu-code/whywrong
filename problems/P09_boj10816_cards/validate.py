import sys


def fail(m):
    sys.stderr.write(m + "\n")
    sys.exit(1)

t = sys.stdin.read().strip().split("\n")
if len(t) != 4:
    fail(f"줄 수 {len(t)} != 4")
try:
    n = int(t[0])
    cards = list(map(int, t[1].split()))
    m = int(t[2])
    qs = list(map(int, t[3].split()))
except ValueError:
    fail("정수 형식 오류")
L = 10**7
if not (1 <= n <= 500000 and 1 <= m <= 500000):
    fail(f"N, M 범위 위반: {n} {m}")
if len(cards) != n or len(qs) != m:
    fail("개수가 N 또는 M과 다름")
if any(not -L <= x <= L for x in cards) or any(not -L <= x <= L for x in qs):
    fail("값 범위 위반")
