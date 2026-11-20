import sys

input = sys.stdin.readline
n, k = map(int, input().split())
a = list(map(int, input().split()))
result = 0
temp = 0
for i in range(n):
    temp += a[i]
    if i >= k:
        temp -= a[i - k]
    if i >= k - 1:
        result = max(result, temp)
print(result)
