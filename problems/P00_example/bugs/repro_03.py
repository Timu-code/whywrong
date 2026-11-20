import sys

data = sys.stdin.read().split()
n = int(data[0])
a = list(map(int, data[1:1 + n]))
# 실수: 양수를 모두 더하면 최대라고 생각함 (연속 조건을 무시, 사이의 음수를 건너뜀)
pos = [x for x in a if x > 0]
print(sum(pos) if pos else max(a))
