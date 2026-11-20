import sys

input = sys.stdin.readline
k, n = map(int, input().split())
a = [int(input()) for _ in range(k)]
start, end = 0, max(a)
result = 0
while start <= end:
    mid = (start + end) // 2
    cnt = sum(x // mid for x in a)
    if cnt >= n:
        result = mid
        start = mid + 1
    else:
        end = mid - 1
print(result)
