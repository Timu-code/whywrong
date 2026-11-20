import sys

input = sys.stdin.readline
n, k = map(int, input().split())
a = list(map(int, input().split()))
temp = sum(a[:k])
result = temp
# 실수: 마지막 구간을 빠뜨림 (range의 끝을 n-1로)
for i in range(k, n - 1):
    temp += a[i] - a[i - k]
    result = max(result, temp)
print(result)
