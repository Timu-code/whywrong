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
        # 실수: 큐가 아니라 처음 목록 pr의 최댓값과 비교 → 가장 중요한 문서를 인쇄한 뒤에는 영원히 회전
        if p == max(pr):
            cnt += 1
            if i == m:
                print(cnt)
                break
        else:
            q.append((i, p))
