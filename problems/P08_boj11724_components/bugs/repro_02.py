import sys
from collections import deque

input = sys.stdin.readline
n, m = map(int, input().split())
g = {}
for _ in range(m):
    u, v = map(int, input().split())
    g.setdefault(u, []).append(v)
    g.setdefault(v, []).append(u)
seen = set()
cnt = 0
for s in g:
    if s in seen:
        continue
    cnt += 1
    q = deque([s])
    seen.add(s)
    while q:
        x = q.popleft()
        for y in g[x]:
            if y not in seen:
                seen.add(y)
                q.append(y)
print(cnt)
