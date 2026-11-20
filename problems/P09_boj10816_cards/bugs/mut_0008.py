import sys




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
    while lo <= hi:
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
