import sys


def fail(m):
    sys.stderr.write(m + "\n")
    sys.exit(1)


lines = sys.stdin.read().strip().split("\n")
try:
    n, m = map(int, lines[0].split())
except (ValueError, IndexError):
    fail("첫 줄은 정수 2개")
if not (1 <= n <= 100000 and 1 <= m <= 100000):
    fail(f"N, M 범위 위반: {n} {m}")
if len(lines) != 2 + m:
    fail(f"줄 수 {len(lines)} != 2 + M")
try:
    a = list(map(int, lines[1].split()))
except ValueError:
    fail("둘째 줄에 정수가 아닌 값")
if len(a) != n or any(not 1 <= x <= 1000 for x in a):
    fail("둘째 줄 개수 또는 값 범위 위반")
for line in lines[2:]:
    try:
        i, j = map(int, line.split())
    except ValueError:
        fail(f"질의 형식 오류: {line!r}")
    if not 1 <= i <= j <= n:
        fail(f"질의 범위 위반: {i} {j}")
