import sys

input = sys.stdin.readline
n = int(input())
p, m = [], []
for _ in range(n):
    x = int(input())
    # 실수: 1도 양수와 함께 묶음 (1 * x < 1 + x)
    if x > 0:
        p.append(x)
    else:
        m.append(x)
p.sort(reverse=True)
m.sort()
result = 0
for g in (p, m):
    for j in range(0, len(g) - 1, 2):
        result += g[j] * g[j + 1]
    if len(g) % 2 == 1:
        result += g[-1]
print(result)
