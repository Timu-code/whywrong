import sys

input = sys.stdin.readline
n, m = map(int, input().split())
a = list(map(int, input().split()))
s = [0] * (n + 1)
for i in range(1, n + 1):
    s[i] = s[i - 1] + a[i - 1]
for _ in range(m):
    x, y = map(int, input().split())
    # 실수: s[x - 1]이 아니라 s[x]를 빼서 x번째 수가 빠짐
    print(s[y] - s[x])
