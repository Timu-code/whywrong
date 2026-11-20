import sys

d = list(map(int, sys.stdin.read().split()))
t = d[0]
p = 1
out = []
for _ in range(t):
    n, m = d[p], d[p + 1]
    pr = d[p + 2:p + 2 + n]
    p += 2 + n
    q = list(range(n))          # 문서 번호의 큐 (리스트로 직접 회전)
    printed = 0
    while True:
        head = q[0]
        if any(pr[x] > pr[head] for x in q[1:]):
            q = q[1:] + [head]
        else:
            q = q[1:]
            printed += 1
            if head == m:
                out.append(str(printed))
                break
print("\n".join(out))
