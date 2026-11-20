import sys

input = sys.stdin.readline
k, n = map(int, input().split())
a = [int(input()) for _ in range(k)]
# 실수: 탐색 상한을 가장 짧은 랜선 길이로 잡음 (긴 랜선에서 여러 개를 잘라낼 수 있음)
start, end = 1, min(a)
result = 1
while start <= end:
    mid = (start + end) // 2
    if sum(x // mid for x in a) >= n:
        result = mid
        start = mid + 1
    else:
        end = mid - 1
print(result)
