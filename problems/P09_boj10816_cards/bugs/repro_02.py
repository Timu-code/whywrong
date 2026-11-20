import sys

input = sys.stdin.readline
n = int(input())
cnt = {}
for x in input().split():
    cnt[x] = cnt.get(x, 0) + 1
m = int(input())
print(" ".join(str(cnt[q]) for q in input().split()))
