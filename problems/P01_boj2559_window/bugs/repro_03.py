import sys

input = sys.stdin.readline
n, k = map(int, input().split())
a = list(map(int, input().split()))
# 실수: 구간마다 다시 더함 O(N*K) → 큰 입력에서 시간 초과
result = -10**9
for i in range(n - k + 1):
    s = 0
    for j in range(i, i + k):
        s += a[j]
    result = max(result, s)
print(result)
