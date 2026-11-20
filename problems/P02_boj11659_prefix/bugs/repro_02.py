import sys

input = sys.stdin.readline
n, m = map(int, input().split())
a = list(map(int, input().split()))
for _ in range(m):
    x, y = map(int, input().split())
    print(sum(a[x - 1:y]))
