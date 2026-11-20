import sys

input = sys.stdin.readline
n = int(input())
p, m = [], []
result = 0
for _ in range(n):
    x = int(input())
    if x == 1:
        result += 1
    elif x > 1:
        p.append(x)
    else:
        m.append(x)
p.sort(reverse=True)
m.sort()
for g in (p, m):
    # 실수: 개수가 홀수일 때를 처리하지 않아 g[j + 1]에서 인덱스 범위 오류
    for j in range(0, len(g), 2):
        result += g[j] * g[j + 1]
print(result)
