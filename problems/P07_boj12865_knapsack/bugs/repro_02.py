import sys

input = sys.stdin.readline
n, k = map(int, input().split())
items = [tuple(map(int, input().split())) for _ in range(n)]
# 실수: 무게 대비 가치가 높은 순으로 담는 그리디 (0/1 배낭에서는 최적이 아님)
items.sort(key=lambda x: x[1] / x[0], reverse=True)
cap, total = k, 0
for w, v in items:
    if w <= cap:
        cap -= w
        total += v
print(total)
