import sys

input = sys.stdin.readline
k, n = map(int, input().split())
a = [int(input()) for _ in range(k)]
length = max(a)
while sum(x // length for x in a) < n:
    length -= 1
print(length)
