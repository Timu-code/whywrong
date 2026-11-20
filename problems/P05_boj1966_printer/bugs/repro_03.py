import sys
from collections import deque

input = sys.stdin.readline
out = []
for _ in range(int(input())):
    n, m = map(int, input().split())
    q = deque(enumerate(map(int, input().split())))
    cnt = 0
    while q:
        i, p = q.popleft()
        if any(p < x[1] for x in q):
            q.append((i, p))
        else:
            cnt += 1
            if i == m:
                out.append(cnt)
                break
print(" ".join(map(str, out)))   # 실수: 테스트 케이스마다 줄을 바꿔야 하는데 한 줄에 출력
