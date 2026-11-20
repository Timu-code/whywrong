import sys

input = sys.stdin.readline
n = int(input())
cards = set(map(int, input().split()))     # 실수: 집합으로 바꿔 같은 수가 여러 장인 정보가 사라짐
m = int(input())
print(" ".join("1" if int(q) in cards else "0" for q in input().split()))
