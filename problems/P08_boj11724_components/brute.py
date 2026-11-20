import sys

d = list(map(int, sys.stdin.read().split()))
n, m = d[0], d[1]
parent = list(range(n + 1))


def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


for i in range(m):
    u, v = d[2 + 2 * i], d[3 + 2 * i]
    parent[find(u)] = find(v)
print(len({find(x) for x in range(1, n + 1)}))
