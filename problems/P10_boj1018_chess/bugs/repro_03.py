import sys

input = sys.stdin.readline
n, m = map(int, input().split())
b = [input().rstrip() for _ in range(n)]
# 실수: 잘라낼 8x8 위치를 고르지 않고 맨 왼쪽 위 8x8만 검사
cnt = 0
for x in range(8):
    for y in range(8):
        want = "W" if (x + y) % 2 == 0 else "B"
        if b[x][y] != want:
            cnt += 1
print(min(cnt, 64 - cnt))
