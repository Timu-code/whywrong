# P10. 체스판 다시 칠하기 (백준 1018, Silver IV)

M×N 보드의 각 칸이 검은색(B) 또는 흰색(W)이다. 보드에서 **8×8 부분**을 잘라 체스판(인접한 칸의 색이 서로 다름)으로 만들 때, 다시 칠해야 하는 칸 수의 최솟값을 구한다. 체스판은 맨 왼쪽 위가 흰색인 경우와 검은색인 경우 두 가지다.

## 입력
- 첫째 줄: N M (8 ≤ N, M ≤ 50)
- 다음 N줄: 길이 M의 문자열 (B 또는 W)

## 출력
- 다시 칠해야 하는 칸 수의 최솟값

## 예제
입력
```
8 8
WBWBWBWB
BWBWBWBW
WBWBWBWB
BWBBBWBW
WBWBWBWB
BWBWBWBW
WBWBWBWB
BWBWBWBW
```
출력
```
1
```
