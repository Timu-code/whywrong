import sys

input = sys.stdin.readline
n = int(input())
s = [0] + [int(input()) for _ in range(n)]
d = [0] * (n + 1)
d[1] = s[1]
if n >= 2:
    d[2] = s[1] + s[2]
for i in range(3, n + 1):
    d[i] = max(d[i - 2], d[i - 3] + s[i - 1]) + s[i]
# 실수: 마지막 계단을 꼭 밟아야 한다는 조건을 잊고 마지막 두 칸 중 큰 값을 출력
print(max(d[n], d[n - 1]))
