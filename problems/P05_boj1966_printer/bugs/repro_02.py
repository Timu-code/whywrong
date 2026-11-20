import sys
from collections import deque

input = sys.stdin.readline
for _ in range(int(input())):
    n, m = map(int, input().split())
    pr = list(map(int, input().split()))
    q = deque(enumerate(pr))
    cnt = 0
    while q:
        i, p = q.popleft()
        if p == max(pr):
            cnt += 1
            if i == m:
                print(cnt)
                break
        else:
            q.append((i, p))
