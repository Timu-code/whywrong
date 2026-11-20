import sys

input = sys.stdin.readline
n, k = map(int, input().split())
a = list(map(int, input().split()))
result = -10**9
for i in range(n - k + 1):
    s = 0
    for j in range(i, i + k):
        s += a[j]
    result = max(result, s)
print(result)
