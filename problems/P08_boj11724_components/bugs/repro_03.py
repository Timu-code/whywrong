import sys
from collections import deque

input = sys.stdin.readline
n, m = map(int, input().split())
g = [[] for _ in range(n + 1)]
for _ in range(m):
    u, v = map(int, input().split())
    g[u].append(v)          # 실수: 방향 없는 그래프인데 한쪽 방향만 저장
seen = [False] * (n + 1)
cnt = 0
for s in range(1, n + 1):
    if seen[s]:
        continue
    cnt += 1
    seen[s] = True
    q = deque([s])
    while q:
        x = q.popleft()
        for y in g[x]:
            if not seen[y]:
                seen[y] = True
                q.append(y)
print(cnt)
