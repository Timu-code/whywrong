import sys

data = sys.stdin.read().split()
n = int(data[0])
a = list(map(int, data[1:1 + n]))
pos = [x for x in a if x > 0]
print(sum(pos) if pos else max(a))
