import sys

input = sys.stdin.readline
n, k = map(int, input().split())
a = list(map(int, input().split()))
temp = sum(a[:k])
result = temp
for i in range(k, n - 1):
    temp += a[i] - a[i - k]
    result = max(result, temp)
print(result)
