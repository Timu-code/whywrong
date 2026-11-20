import sys

input = sys.stdin.readline
n, k = map(int, input().split())
dp = [0] * (k + 1)
for _ in range(n):
    w, v = map(int, input().split())
    # 실수: 무게를 작은 쪽부터 갱신해 같은 물건을 여러 번 넣게 됨 (무한 배낭)
    for c in range(w, k + 1):
        dp[c] = max(dp[c], dp[c - w] + v)
print(dp[k])
