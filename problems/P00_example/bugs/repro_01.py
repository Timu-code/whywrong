import sys

# 흔한 실수: 최댓값을 0으로 초기화 → 모든 원소가 음수면 0을 출력
data = sys.stdin.read().split()
n = int(data[0])
a = list(map(int, data[1:1 + n]))
best = cur = 0
for x in a:
    cur = max(0, cur + x)
    best = max(best, cur)
print(best)
