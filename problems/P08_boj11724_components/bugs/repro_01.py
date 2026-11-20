import sys

input = sys.stdin.readline
n, m = map(int, input().split())
g = [[] for _ in range(n + 1)]
for _ in range(m):
    u, v = map(int, input().split())
    g[u].append(v)
    g[v].append(u)
seen = [False] * (n + 1)


def dfs(x):
    # 실수: 재귀 한도를 늘리지 않음 → 긴 경로(정점 1000개)에서 RecursionError
    seen[x] = True
    for y in g[x]:
        if not seen[y]:
            dfs(y)


cnt = 0
for i in range(1, n + 1):
    if not seen[i]:
        dfs(i)
        cnt += 1
print(cnt)
