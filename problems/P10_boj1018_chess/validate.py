import sys


def fail(m):
    sys.stderr.write(m + "\n")
    sys.exit(1)

t = sys.stdin.read().strip().split("\n")
try:
    n, m = map(int, t[0].split())
except (ValueError, IndexError):
    fail("첫 줄은 정수 2개")
if not (8 <= n <= 50 and 8 <= m <= 50):
    fail(f"N, M 범위 위반: {n} {m}")
rows = [x.strip() for x in t[1:]]
if len(rows) != n:
    fail(f"행 수 {len(rows)} != N {n}")
for row in rows:
    if len(row) != m or any(c not in "BW" for c in row):
        fail(f"행 길이 또는 문자 위반: {row!r}")
