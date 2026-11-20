"""P00 입력 검증기. 유효하면 exit 0, 아니면 이유를 stderr에 쓰고 exit 1."""
import sys


def fail(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(1)


lines = sys.stdin.read().strip().split("\n")
if len(lines) != 2:
    fail(f"줄 수가 2가 아님: {len(lines)}")
try:
    n = int(lines[0].strip())
    a = [int(x) for x in lines[1].split()]
except ValueError:
    fail("정수가 아닌 값이 있음")
if not 1 <= n <= 100:
    fail(f"n 범위 위반: {n}")
if len(a) != n:
    fail(f"원소 개수 {len(a)} != n {n}")
for x in a:
    if not -1000 <= x <= 1000:
        fail(f"값 범위 위반: {x}")
sys.exit(0)
