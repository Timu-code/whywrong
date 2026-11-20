import sys

d = sys.stdin.read().split()
n = int(d[0])
cards = list(map(int, d[1:1 + n]))
m = int(d[1 + n])
qs = list(map(int, d[2 + n:2 + n + m]))
print(" ".join(str(sum(1 for c in cards if c == q)) for q in qs))
