import sys

input = sys.stdin.readline
n = int(input())
p, m = [], []
result = 0
for _ in range(n):
    x = int(input())
    if x == 1:
        result += 1
    elif x >= 0:          # 실수: 0을 양수 쪽에 넣어 남는 음수를 0으로 지우지 못함
        p.append(x)
    else:
        m.append(x)
p.sort(reverse=True)
m.sort()
for g in (p, m):
    for j in range(0, len(g) - 1, 2):
        result += g[j] * g[j + 1]
    if len(g) % 2 == 1:
        result += g[-1]
print(result)
