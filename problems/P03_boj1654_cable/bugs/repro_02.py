import sys

input = sys.stdin.readline
k, n = map(int, input().split())
a = [int(input()) for _ in range(k)]
start, end = 1, min(a)
result = 1
while start <= end:
    mid = (start + end) // 2
    if sum(x // mid for x in a) >= n:
        result = mid
        start = mid + 1
    else:
        end = mid - 1
print(result)
