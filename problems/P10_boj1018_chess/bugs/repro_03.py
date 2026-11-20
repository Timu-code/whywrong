import sys

input = sys.stdin.readline
n, m = map(int, input().split())
b = [input().rstrip() for _ in range(n)]
cnt = 0
for x in range(8):
    for y in range(8):
        want = "W" if (x + y) % 2 == 0 else "B"
        if b[x][y] != want:
            cnt += 1
print(min(cnt, 64 - cnt))
