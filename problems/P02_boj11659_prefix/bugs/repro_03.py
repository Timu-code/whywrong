import sys

input = sys.stdin.readline
n, m = map(int, input().split())
a = list(map(int, input().split()))
s = [0] * (n + 1)
for i in range(1, n + 1):
    s[i] = s[i - 1] + a[i - 1]
ans = []
for _ in range(m):
    x, y = map(int, input().split())
    ans.append(s[y] - s[x - 1])
print(*ans)          # 실수: 질의마다 줄을 바꿔야 하는데 한 줄에 공백으로 출력
