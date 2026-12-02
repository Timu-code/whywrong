# WhyWrong (반례 탐정)

[![tests](https://github.com/Timu-code/whywrong/actions/workflows/tests.yml/badge.svg)](https://github.com/Timu-code/whywrong/actions/workflows/tests.yml)

알고리즘 과제의 틀린 코드를 넣으면, **그 코드가 틀리는 가장 작은 입력(반례)** 과 **틀린 이유**를 찾아 주는 도구다.
AI(로컬 LLM)는 입력 후보와 원인 설명만 내고, 반례인지는 정답 코드와 실제로 실행해 비교해서 정한다. 그래서 AI가 틀려도 반례는 틀리지 않는다.

![결과 화면: 반례 입력, 기대 출력과 실제 출력, AI 추정 원인](docs/screenshots/4_result_ai.png)

## 동작 방식

![반례를 찾는 과정](docs/figures/pipeline.png)

1. **입력 만들기:** 무작위, 문제별 경계값, AI가 코드를 읽고 의심 지점을 겨냥한 입력
2. **규칙 검사:** 문제의 입력 조건(`validate.py`)을 어긴 입력은 버린다
3. **실행 비교:** 정답 코드와 출력이 다르거나(WA) 시간 초과(TLE)·실행 오류(RE)면 반례
4. **반례 줄이기:** 여전히 틀리는 가장 작은 입력으로 줄인다
5. **원인 확정·설명:** TLE·RE·출력 형식은 규칙으로 확정하고, 나머지는 AI가 원인과 의심 줄을 추정한다

## 주요 결과

백준 문제 10개, 버그 132개, 같은 예산(버그당 입력 200개 또는 60초), 시드 3개, AI 모델 qwen2.5-coder 3B.

| 결과                                     | 값                                | 파일                                       |
| ---------------------------------------- | --------------------------------- | ------------------------------------------ |
| 반례 발견율: 무작위 / AI + 무작위 / AI만 | 91.7% / 93.7% / 76.3%             | `results/main/rq1_kill_rate.csv`           |
| 무작위로 드물게만 틀리는 버그 11개       | 무작위 0%, AI + 무작위 24%        | `results/main/rq2_by_difficulty.csv`       |
| AI 입력 중 규칙 위반 (3B → 7B)           | 41% → 16% (시간은 2.6배)          | `results/main/rq3_model_size.csv`          |
| AI 원인 설명 (재현 버그 30개)            | 틀린 줄 50% 적중, 설명이 맞음 7개 | `results/diag_review_qwen2.5-coder_3b.csv` |

경계값 생성기가 있는 방법(`edge`, `hybrid`)은 모두 100%였다. 자세한 표와 그래프는 `results/main/`에 있다.

## 시작하기

Windows, Python 3.12. 명령은 저장소 폴더에서 실행한다.

```
git clone https://github.com/Timu-code/whywrong.git
cd whywrong
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q        # 설치 확인
.venv\Scripts\python -m web.app          # 웹 → http://127.0.0.1:5000
```

AI 방법과 원인 설명에는 [Ollama](https://ollama.com)가 필요하다. 실험에 쓴 모델은 qwen2.5-coder다.

```
ollama pull qwen2.5-coder:3b             # 기본 모델 (1.5b, 7b도 실험함)
```

**다른 모델도 쓸 수 있다.** Ollama에 설치한 모델(예: `ollama pull llama3.2:3b`)은 웹의 모델 선택지에 자동으로 나오고, 명령줄에서는 `--model`로 고른다.

> **주의:** 제출한 코드는 이 PC에서 그대로 실행된다(시간 제한만 있고 격리는 없음). 서버는 이 PC(`127.0.0.1`)에서만 열린다.

## 사용법

아래 `python`은 `.venv\Scripts\python`이다.

```
# 반례 찾기 (방법: random, edge, llm, llm_random, hybrid)
python -m src.pipeline --problem P01 --code problems/P01_boj2559_window/bugs/repro_01.py --method hybrid --minimize --diagnose

# 결과 재현: 원자료에서 표·그래프·검산을 다시 만들고 저장소와 같은지 확인 (AI 필요 없음)
python tools/reproduce.py

# 실험 다시 돌리기 (끊기면 같은 명령으로 이어서)
python eval/run_eval.py --config configs/exp_main.yaml
```

출력 예:
```
반례 발견 (WA) - 3번째 실행
----- 입력 -----
2
-813 -827
----- 기대 출력 -----
-813
----- 실제 출력 -----
0
```

**웹:** Python, C, C++, Java(클래스 이름 `Main`), JavaScript, TypeScript 코드를 낼 수 있다(그 PC에 설치된 언어만 보임). Python 코드는 "반례로 실행 따라가기"로 줄마다 바뀐 변수를 볼 수 있다. 예비 사용 평가는 `/study/<참가자>/1`, 결과 내려받기는 `/study/export`.

## 방법 5종

문제별 경계값 생성기(`edge`)에는 문제를 아는 사람의 지식이 들어 있어, 그것이 없을 때와 있을 때로 나눠 비교한다.

| 경계값 생성기 | 방법         | 입력 후보                                           |
| ------------- | ------------ | --------------------------------------------------- |
| 없음          | `random`     | 문제 조건 안의 무작위                               |
| 없음          | `llm`        | AI 입력만 (한 번에 5개, 최대 3번)                   |
| 없음          | `llm_random` | AI 입력을 예산의 1/4까지, 나머지는 무작위           |
| 있음          | `edge`       | 작은 크기·특수한 값, 최대 크기·극단값               |
| 있음          | `hybrid`     | AI 입력 먼저, 남은 예산은 경계값 → 무작위 (웹 기본) |

## 문제와 버그

백준 문제 10개마다 재현 버그 3개(흔한 실수를 사람이 재현)와 변이 버그(정답 코드에 실수를 한 군데씩 자동으로 넣음)를 둔다. 평가 버그는 재현 30개 + 변이 102개 = 132개다.

| ID  | 문제                    | 알고리즘        | 재현 버그 (원인 유형)                                                       |
| --- | ----------------------- | --------------- | --------------------------------------------------------------------------- |
| P01 | 2559 수열               | 슬라이딩 윈도우 | 최댓값 0 초기화 (INIT), 마지막 구간 누락 (BOUND), O(NK) (TLE)               |
| P02 | 11659 구간 합 구하기 4  | 누적합          | `s[x]`를 뺌 (BOUND), 질의마다 합 (TLE), 한 줄에 출력 (IO)                   |
| P03 | 1654 랜선 자르기        | 매개변수 탐색   | 0으로 나누기 (RTE), 상한을 최솟값으로 (BOUND), 선형 탐색 (TLE)              |
| P04 | 1744 수 묶기            | 그리디          | 1을 묶음 (CASE), 0을 양수 쪽에 (LOGIC), 홀수 개 처리 누락 (RTE)             |
| P05 | 1966 프린터 큐          | 큐 시뮬레이션   | 회전 무시 (LOGIC), 처음 최댓값 고정 (LOGIC), 한 줄에 출력 (IO)              |
| P06 | 2579 계단 오르기        | DP              | n=1·2 인덱스 오류 (RTE), 세 계단 조건 누락 (LOGIC), 마지막 계단 무시 (CASE) |
| P07 | 12865 평범한 배낭       | 0/1 배낭 DP     | 정방향 갱신 (LOGIC), 비율 그리디 (LOGIC), 배열 크기 K (BOUND)               |
| P08 | 11724 연결 요소의 개수  | DFS/BFS         | 재귀 한도 (RTE), 고립 정점 누락 (CASE), 단방향 간선 (LOGIC)                 |
| P09 | 10816 숫자 카드 2       | 이분 탐색·해시  | `list.count` (TLE), 없는 키 (RTE), 집합 사용 (LOGIC)                        |
| P10 | 1018 체스판 다시 칠하기 | 브루트포스      | 한쪽 색만 비교 (CASE), 마지막 시작 위치 누락 (BOUND), 왼쪽 위 8x8만 (LOGIC) |

`P00`(최대 연속 부분합)은 예시 문제로 평가에서 뺐다. 문제 폴더에는 문제 요약(`problem.md`), 정답(`solution.py`), 단순 풀이(`brute.py`), 입력 생성기·검증기(`gen.py`, `validate.py`), 오답 코드(`bugs/`)가 있다. 새 문제 추가는 [docs/add_problem.md](docs/add_problem.md).

## 실험과 결과 파일

설정은 `configs/`, 결과는 `results/`, 원자료는 `results/raw/`(gzip). 본 실험 코드는 태그 `exp-main`.

| 실험                                                      | 결과                                                   |
| --------------------------------------------------------- | ------------------------------------------------------ |
| ①② 방법 비교, 버그 유형·난이도별                          | `results/main/` (표·그래프, 교차 검산 `crosscheck.md`) |
| ③ AI 모델 크기 (1.5B·3B·7B)                               | `results/main/rq3_model_size.csv`                      |
| ④ 원인 진단 정확도                                        | `results/diag_review_qwen2.5-coder_3b.csv`             |
| 시스템 정확성 검증                                        | `results/self_check.csv`                               |
| 예산을 줄였을 때 (천장 효과 확인)                         | `results/budget_check.md`                              |
| AI 오류 분석, 프롬프트 개선                               | `results/ai_errors.txt`, `results/prompt_v3.md`        |
| 원인 진단에 실행 기록 넣기 (미채택), AI 없이 의심 줄 찾기 | `results/diag_v4.md`, `results/localize.md`            |
| 예비 사용 평가                                            | `results/user_study.md`                                |

결과 한 줄의 형식은 [docs/interfaces.md](docs/interfaces.md). 커밋마다 GitHub Actions가 테스트와 재현 스크립트를 돌린다(AI 없이).

## 구성

```
src/        반례 찾기 엔진: 실행·판정, 입력 생성(방법 5종), AI 호출, 최소화, 원인 진단, 실행 따라가기
web/        웹 화면·API·DB (Flask + SQLite)
eval/       실험 실행, 결과 표·그래프
tools/      문제 점검, 변이 버그 생성, 정확성 검증, 한 줄 재현
problems/   문제 패키지 10개 (+ 예시 P00)
prompts/    AI 프롬프트
configs/    실험 설정
results/    실험 결과
docs/       구조 그림(figures/, 원본 HTML은 src/), 화면 캡처, 형식 문서, 문제 추가 가이드
tests/      테스트 (기본 80개, 느린 테스트 포함 124개)
```

구조 그림 PNG는 `python docs/figures/export.py`로 원본 HTML에서 다시 만든다.

## 출처

문제: [Baekjoon Online Judge](https://www.acmicpc.net). 문제 원문의 저작권은 원 출제자와 각 권리자에게 있다. `problem.md`는 입출력 조건만 직접 요약했고, 테스트 데이터는 `gen.py`로 만든다. 웹 글꼴: Pretendard (SIL OFL 1.1).
