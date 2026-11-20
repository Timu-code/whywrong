import sys

input = sys.stdin.readline
n, k = map(int, input().split())
items = [tuple(map(int, input().split())) for _ in range(n)]
items.sort(key=lambda x: x[1] / x[0], reverse=True)
cap, total = k, 0
for w, v in items:
    if w <= cap:
        cap -= w
        total += v
print(total)
