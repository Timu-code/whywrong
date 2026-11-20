import sys
from functools import lru_cache

d = list(map(int, sys.stdin.read().split()))
n = d[0]
a = tuple(d[1:1 + n])


@lru_cache(maxsize=None)
def best(mask):
    # mask: 아직 처리하지 않은 수들의 집합
    if mask == 0:
        return 0
    i = (mask & -mask).bit_length() - 1
    rest = mask & ~(1 << i)
    res = a[i] + best(rest)               # i를 혼자 둠
    j = rest
    while j:
        b = (j & -j).bit_length() - 1
        res = max(res, a[i] * a[b] + best(rest & ~(1 << b)))
        j &= j - 1
    return res


print(best((1 << n) - 1))
