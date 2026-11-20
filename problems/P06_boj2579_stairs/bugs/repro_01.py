import sys

input = sys.stdin.readline
n = int(input())
s = [int(input()) for _ in range(n)]
d = [0] * n
# 실수: n이 1, 2일 때를 따로 처리하지 않아 인덱스 범위 오류
d[0] = s[0]
d[1] = s[0] + s[1]
d[2] = max(s[0] + s[2], s[1] + s[2])
for i in range(3, n):
    d[i] = max(d[i - 3] + s[i - 1] + s[i], d[i - 2] + s[i])
print(d[n - 1])
