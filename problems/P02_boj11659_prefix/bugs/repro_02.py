import sys

input = sys.stdin.readline
n, m = map(int, input().split())
a = list(map(int, input().split()))
for _ in range(m):
    x, y = map(int, input().split())
    # 실수: 질의마다 직접 더함 O(NM) → 큰 입력에서 시간 초과
    print(sum(a[x - 1:y]))
