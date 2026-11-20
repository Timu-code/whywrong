import sys

input = sys.stdin.readline
n, k = map(int, input().split())
dp = [0] * k            # 실수: 크기를 k로 잡아 무게 합이 정확히 k인 경우를 표현하지 못함
for _ in range(n):
    w, v = map(int, input().split())
    for c in range(k - 1, w - 1, -1):
        dp[c] = max(dp[c], dp[c - w] + v)
print(dp[k - 1])
