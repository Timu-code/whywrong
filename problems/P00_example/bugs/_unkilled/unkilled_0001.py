# 정답과 구별되지 않은 변이 (const_pm1): 7행 `1 + n` → `2 + n`
import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = list(map(int, data[1:2 + n]))
    best = cur = a[0]
    for x in a[1:]:
        cur = max(x, cur + x)
        best = max(best, cur)
    print(best)


main()
