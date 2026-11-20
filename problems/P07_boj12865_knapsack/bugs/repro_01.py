import sys

input = sys.stdin.readline
n, k = map(int, input().split())
dp = [0] * (k + 1)
for _ in range(n):
    w, v = map(int, input().split())
    for c in range(w, k + 1):
        dp[c] = max(dp[c], dp[c - w] + v)
print(dp[k])
