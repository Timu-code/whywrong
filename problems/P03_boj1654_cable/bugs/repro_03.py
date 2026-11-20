import sys

input = sys.stdin.readline
k, n = map(int, input().split())
a = [int(input()) for _ in range(k)]
# 실수: 이분 탐색 대신 가장 긴 길이부터 1씩 줄이며 확인 → 길이가 크면 시간 초과
length = max(a)
while sum(x // length for x in a) < n:
    length -= 1
print(length)
