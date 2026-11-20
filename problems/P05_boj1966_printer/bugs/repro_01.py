import sys

input = sys.stdin.readline
for _ in range(int(input())):
    n, m = map(int, input().split())
    pr = list(map(int, input().split()))
    # 실수: 회전을 무시하고 "더 중요한 문서 수 + 앞쪽의 같은 중요도 문서 수 + 1"로 계산
    higher = sum(1 for x in pr if x > pr[m])
    same_before = sum(1 for x in pr[:m] if x == pr[m])
    print(higher + same_before + 1)
