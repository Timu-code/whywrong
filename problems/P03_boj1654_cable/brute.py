import sys

d = list(map(int, sys.stdin.read().split()))
k, n = d[0], d[1]
a = d[2:2 + k]
for length in range(max(a), 0, -1):
    if sum(x // length for x in a) >= n:
        print(length)
        break
