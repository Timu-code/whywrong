import sys
from collections import Counter

# 원래 맞은 풀이는 길이 2천만 배열(음수는 파이썬 음수 인덱스로 처리)을 썼다.
# 결과는 같지만 실행마다 메모리를 크게 써서, 같은 동작의 Counter 버전을 정답 코드로 쓴다.
input = sys.stdin.readline
n = int(input())
cnt = Counter(input().split())
m = int(input())
print(" ".join(str(cnt[x]) for x in input().split()))
