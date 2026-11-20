import sys

input = sys.stdin.readline
n = int(input())
cards = list(map(int, input().split()))
m = int(input())
qs = list(map(int, input().split()))
print(" ".join(str(cards.count(q)) for q in qs))
