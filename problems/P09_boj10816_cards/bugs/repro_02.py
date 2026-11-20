import sys

input = sys.stdin.readline
n = int(input())
cnt = {}
for x in input().split():
    cnt[x] = cnt.get(x, 0) + 1
m = int(input())
# 실수: 없는 수를 조회할 때 기본값을 주지 않아 KeyError
print(" ".join(str(cnt[q]) for q in input().split()))
