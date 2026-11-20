import sys

# 정렬 + 이분 탐색(lower/upper bound 직접 구현) 풀이.
# 원래 맞은 풀이는 길이 2천만 배열로 개수를 셌는데, 실행마다 메모리를 크게 써서
# 같은 결과를 내는 이분 탐색 풀이를 정답 코드로 쓴다(이 문제의 대표 풀이 중 하나).
input = sys.stdin.readline


def lower_bound(arr, x):
    lo, hi = 0, len(arr)
    while lo < hi:
        mid = (lo + hi) // 2
        if arr[mid] < x:
            lo = mid + 1
        else:
            hi = mid
    return lo


def upper_bound(arr, x):
    lo, hi = 0, len(arr)
    while lo < hi:
        mid = (lo + hi) // 2
        if arr[mid] <= x:
            lo = mid + 1
        else:
            hi = mid
    return lo


n = int(input())
cards = sorted(map(int, input().split()))
m = int(input())
qs = list(map(int, input().split()))
print(" ".join(str(upper_bound(cards, q) - lower_bound(cards, q)) for q in qs))
