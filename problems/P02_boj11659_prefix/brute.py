import sys

d = sys.stdin.read().split()
n, m = int(d[0]), int(d[1])
a = list(map(int, d[2:2 + n]))
p = 2 + n
out = []
for _ in range(m):
    i, j = int(d[p]), int(d[p + 1])
    p += 2
    out.append(str(sum(a[i - 1:j])))
print("\n".join(out))
