import sys

input = sys.stdin.readline
for _ in range(int(input())):
    n, m = map(int, input().split())
    pr = list(map(int, input().split()))
    higher = sum(1 for x in pr if x > pr[m])
    same_before = sum(1 for x in pr[:m] if x == pr[m])
    print(higher + same_before + 1)
