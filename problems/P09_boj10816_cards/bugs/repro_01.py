import sys

input = sys.stdin.readline
n = int(input())
cards = list(map(int, input().split()))
m = int(input())
qs = list(map(int, input().split()))
# 실수: 질의마다 list.count로 셈 O(NM) → 큰 입력에서 시간 초과
print(" ".join(str(cards.count(q)) for q in qs))
