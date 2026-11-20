import sys


def fail(m):
    sys.stderr.write(m + "\n")
    sys.exit(1)

t = sys.stdin.read().strip().split("\n")
try:
    k, n = map(int, t[0].split())
    lens = [int(x) for x in t[1:]]
except (ValueError, IndexError):
    fail("정수 형식 오류")
if not (1 <= k <= 10000 and 1 <= n <= 1000000 and k <= n):
    fail(f"K, N 범위 위반: {k} {n}")
if len(lens) != k:
    fail(f"길이 줄 수 {len(lens)} != K {k}")
if any(not 1 <= x <= 2**31 - 1 for x in lens):
    fail("길이 범위 위반")
if sum(lens) < n:
    fail("길이 합 < N (길이 1로도 N개를 못 만듦)")
