import sys

input = sys.stdin.readline
n, m = map(int, input().split())
b = [input().rstrip() for _ in range(n)]
best = 64
for i in range(n - 8):
    for j in range(m - 8):
        cnt = 0
        for x in range(8):
            for y in range(8):
                want = "W" if (x + y) % 2 == 0 else "B"
                if b[i + x][j + y] != want:
                    cnt += 1
        best = min(best, cnt, 64 - cnt)
print(best)
