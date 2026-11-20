import sys

d = list(map(int, sys.stdin.read().split()))
n = d[0]
s = d[1:1 + n]
best = -1


def go(pos, run, total):
    # pos: 현재 위치(0=시작점, i=i번째 계단), run: 연속으로 밟은 계단 수
    global best
    if pos == n:
        best = max(best, total)
        return
    for step in (1, 2):
        nxt = pos + step
        if nxt > n:
            continue
        nrun = run + 1 if step == 1 else 1
        if nrun >= 3:
            continue
        go(nxt, nrun, total + s[nxt - 1])


go(0, 0, 0)
print(best)
