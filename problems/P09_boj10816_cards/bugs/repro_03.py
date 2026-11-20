import sys

input = sys.stdin.readline
n = int(input())
cards = set(map(int, input().split()))
m = int(input())
print(" ".join("1" if int(q) in cards else "0" for q in input().split()))
