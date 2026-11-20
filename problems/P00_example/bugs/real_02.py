import sys

# 흔한 실수: 시작 원소를 건너뜀 (range(1, n)에서 첫 원소를 비교에 포함하지 않음)
data = sys.stdin.read().split()
n = int(data[0])
a = list(map(int, data[1:1 + n]))
best = cur = -10**9
for i in range(1, n):
    cur = max(a[i], cur + a[i])
    best = max(best, cur)
print(best)
