import sys

d = list(map(int, sys.stdin.read().split()))
n, k = d[0], d[1]
items = [(d[2 + 2 * i], d[3 + 2 * i]) for i in range(n)]
best = 0
for mask in range(1 << n):
    w = v = 0
    for i in range(n):
        if mask >> i & 1:
            w += items[i][0]
            v += items[i][1]
    if w <= k:
        best = max(best, v)
print(best)
