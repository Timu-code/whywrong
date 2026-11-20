import sys


def fail(m):
    sys.stderr.write(m + "\n")
    sys.exit(1)

t = sys.stdin.read().strip().split("\n")
try:
    T = int(t[0])
except (ValueError, IndexError):
    fail("첫 줄은 정수 T")
if not 1 <= T <= 100:
    fail(f"T 범위 위반: {T}")
if len(t) != 1 + 2 * T:
    fail(f"줄 수 {len(t)} != 1 + 2T")
for c in range(T):
    try:
        n, m = map(int, t[1 + 2 * c].split())
        pr = list(map(int, t[2 + 2 * c].split()))
    except ValueError:
        fail(f"케이스 {c + 1} 형식 오류")
    if not (1 <= n <= 100 and 0 <= m < n):
        fail(f"케이스 {c + 1}: N, M 범위 위반 {n} {m}")
    if len(pr) != n or any(not 1 <= x <= 9 for x in pr):
        fail(f"케이스 {c + 1}: 중요도 개수 또는 범위 위반")
