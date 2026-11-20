import sys

d = sys.stdin.read().split()
n, m = int(d[0]), int(d[1])
b = d[2:2 + n]
best = 64
for top in range(n - 7):
    for left in range(m - 7):
        for first in "WB":
            other = "B" if first == "W" else "W"
            cost = 0
            for i in range(8):
                for j in range(8):
                    want = first if (i + j) % 2 == 0 else other
                    if b[top + i][left + j] != want:
                        cost += 1
            best = min(best, cost)
print(best)
