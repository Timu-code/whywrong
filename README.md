# whywrong

알고리즘 문제의 오답 코드에 대해 **실행으로 검증된 최소 반례**와 **틀린 이유**를 찾아 주는 도구. 입력 후보는 무작위·경계값 생성과 로컬 LLM(Ollama, CPU 실행)으로 만든다.

## 개요

오답 코드를 정답 코드와 같은 입력으로 실행해 출력이 달라지는 입력(반례)을 찾는다. LLM이 만든 입력도 반드시 입력 검증기와 실제 실행을 통과해야 반례로 인정하므로, LLM이 잘못된 입력을 내도 결과에 섞이지 않는다.

| 단계 | 내용 |
|---|---|
| 후보 생성 | 무작위(`random`), 경계값(`edge`), LLM 표적 입력(`llm`), 결합(`llm_random`, `hybrid`) |
| 입력 검증 | 문제별 `validate.py`로 제약 위반 입력 제거 |
| 차분 실행 | 오답 코드 vs 정답 코드. 출력 다름(WA), 시간 초과(TLE), 런타임 에러(RE)를 반례로 판정 |
| 최소화 | 여전히 실패하는 가장 작은 입력을 탐색 |
| 원인 진단 | 실패 유형·반례 특징 규칙 + LLM 설명 |

진행 상황: 5가지 방법, 입력 검증, 차분 실행, 최소화, 원인 진단, 실험 하네스, 웹(Flask + SQLite) 동작. 본 실험 전.

**방법 비교**

문제별 경계값 생성기(`edge`)에는 문제를 아는 사람의 지식이 들어 있으므로, 그런 생성기가 **없는 경우**와 **있는 경우**로 나눠 비교한다.

| 상황 | 이름 | 입력 후보 |
|---|---|---|
| 전문가 생성기 없음 | `random` | 문제 제약 안의 균일 무작위 입력 |
| | `llm` | LLM이 코드의 의심 지점을 짚고 그 지점을 드러낼 작은 입력을 제안 (라운드당 5개, 최대 3라운드, 무효·통과 결과를 다음 라운드에 피드백) |
| | `llm_random` | `llm` 후보를 예산의 1/4까지 먼저, 나머지는 `random` |
| 전문가 생성기 있음 | `edge` | 작은 n·작은 값 범위(특수한 경우가 자주 나옴) 3 : 최대 크기·극단값 1 |
| | `hybrid` | `llm` 후보를 먼저, 남은 예산은 `edge` → `random` |

모든 방법은 같은 실행 예산(기본 200회 또는 실행 시간 60초, LLM 응답 시간은 제외)으로 비교한다.

## 설치

Python 3.12가 필요하다(3.12.7에서 개발). GPU는 필요 없다.

```
git clone https://github.com/Timu-code/whywrong.git
cd whywrong

py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

설치 확인:
```
.venv\Scripts\python -m pytest -q
```

LLM 방법에는 [Ollama](https://ollama.com)와 모델이 필요하다.
```
ollama pull qwen2.5-coder:1.5b
ollama pull qwen2.5-coder:3b
ollama pull qwen2.5-coder:7b
```

## 사용법

```
# 반례 찾기
python -m src.pipeline --problem P00 --code problems/P00_example/bugs/repro_01.py --method random
python -m src.pipeline --problem P00 --code problems/P00_example/bugs/repro_02.py --method edge --budget 100 --seed 1

# LLM 방법 + 최소화 + 원인 진단 (Ollama 실행 필요)
python -m src.pipeline --problem P01 --code problems/P01_boj2559_window/bugs/repro_01.py --method hybrid --model qwen2.5-coder:3b --minimize --diagnose

# 실험 배치 실행 (중단 후 같은 명령으로 이어서 실행)
python eval/run_eval.py --config configs/smoke.yaml

# 원인 진단 평가: 버그마다 반례 → 최소화 → 진단 → 정답 라벨과 비교
python eval/diag_eval.py --model qwen2.5-coder:3b

# 웹 (http://127.0.0.1:5000)
# 제출 언어: Python, C(gcc), C++(g++), Java(javac, 클래스 이름 Main), JavaScript·TypeScript(Node 22.6 이상)
# 컴파일러·런타임이 없는 언어는 선택지에서 자동으로 빠진다. 실험은 Python 버그만 사용한다.
python -m web.app

# 문제 패키지 점검 (정답·브루트포스 일치, 생성기 출력 검증, 결정성, 시간, 라벨)
python tools/check_problem.py --all

# 로컬 LLM 속도·형식 준수 측정
python tools/bench_llm.py --models qwen2.5-coder:1.5b qwen2.5-coder:3b --runs 3

# 변이 버그 생성 + 모든 버그의 난이도(fail_rate) 계산
python tools/mutate.py --all --max 12
```

출력 예:
```
문제 P00 / 코드 repro_01.py / 방법 random / 시드 0
실행 3회, 무효 입력 0개, 0.199초
반례 발견 (WA) - 3번째 실행
----- 입력 -----
2
-813 -827
----- 기대 출력 -----
-813
----- 실제 출력 -----
0
```

**실행 방식:** 제출 코드는 별도 프로세스에서 시간 제한을 두고 실행한다(기본 인터프리터 `-I -S`). 정답 코드·생성기·검증기는 신뢰할 수 있는 코드라 속도를 위해 같은 프로세스에서 실행한다. 시간 초과는 CPU 부하로 인한 오판정을 막기 위해 제한을 3배로 늘려 한 번 더 확인한 뒤에만 반례로 인정한다.

LLM 호출은 모두 `logs/llm_calls.jsonl`에 기록된다(프롬프트, 응답 원문, 소요 시간, 파싱 성공 여부).

## 문제 패키지

`problems/<ID>_<이름>/`에 문제 하나가 들어 있다. 형식은 [docs/interfaces.md](docs/interfaces.md) 참고.

| 파일 | 내용 |
|---|---|
| `problem.md` | 문제 요약, 입출력 형식, 제약, 예제 |
| `spec.yaml` | 시간 제한, 비교 방식, 생성기 크기, 흔히 틀리는 포인트 |
| `solution.py` / `brute.py` | 정답 / 작은 입력용 단순 풀이 |
| `gen.py` | 입력 생성기 (`--seed --mode random\|small\|max --max_n`, 같은 인자면 같은 출력) |
| `validate.py` | 입력 검증기 (유효하면 종료 코드 0) |
| `bugs/` | 오답 코드(`repro_*`: 흔한 실수를 사람이 재현, `mut_*`: 자동 변이)와 `labels.csv`(버그 유형, 틀린 이유) |

정답 코드는 백준에서 맞은 풀이를 그대로 쓴다(P09만 메모리 때문에 같은 결과를 내는 이분 탐색 풀이로 교체). 문제 설명은 원문을 요약한 것이다.

**문제 출처와 저작권:** 문제는 [Baekjoon Online Judge](https://www.acmicpc.net)의 문제를 바탕으로 한다(번호는 아래 표, 각 문제의 원 출처인 대회·출제자는 해당 문제 페이지의 '출처' 참고). 문제 원문의 저작권은 원 출제자와 각 권리자에게 있다. 이 저장소의 `problem.md`는 원문을 옮기지 않고 입출력 조건만 직접 요약한 것이며, 테스트 데이터는 쓰지 않고 입력 생성기(`gen.py`)로 직접 만든다. 비영리 수업 과제용이다.

| ID | 문제 | 유형 | 재현 버그 (유형) |
|---|---|---|---|
| P00 | 최대 연속 부분합 (예시) | DP | 최댓값 0 초기화 (INIT), 첫 원소 누락 (BOUND), 양수만 합산 (LOGIC) |
| P01 | 백준 2559 수열 | 슬라이딩 윈도우 | 최댓값 0 초기화 (INIT), 마지막 구간 누락 (BOUND), O(NK) (TLE) |
| P02 | 백준 11659 구간 합 구하기 4 | 누적합 | `s[x]`를 뺌 (BOUND), 질의마다 합 (TLE), 한 줄에 출력 (IO) |
| P03 | 백준 1654 랜선 자르기 | 매개변수 탐색 | 시작 0 → 0으로 나누기 (RTE), 상한을 최솟값으로 (BOUND), 선형 탐색 (TLE) |
| P04 | 백준 1744 수 묶기 | 그리디 | 1을 묶음 (CASE), 0을 양수 쪽에 (LOGIC), 홀수 개 처리 누락 (RTE) |
| P05 | 백준 1966 프린터 큐 | 큐 시뮬레이션 | 회전 무시 (LOGIC), 처음 최댓값 고정 (LOGIC), 한 줄에 출력 (IO) |
| P06 | 백준 2579 계단 오르기 | DP | n=1·2 인덱스 오류 (RTE), 연속 세 계단 조건 누락 (LOGIC), 마지막 계단 필수 무시 (CASE) |
| P07 | 백준 12865 평범한 배낭 | 0/1 배낭 DP | 정방향 갱신 (LOGIC), 비율 그리디 (LOGIC), 배열 크기 K (BOUND) |
| P08 | 백준 11724 연결 요소의 개수 | DFS/BFS | 재귀 한도 (RTE), 고립 정점 누락 (CASE), 단방향 간선 (LOGIC) |
| P09 | 백준 10816 숫자 카드 2 | 이분 탐색·해시 | `list.count` (TLE), 없는 키 (RTE), 집합 사용 (LOGIC) |
| P10 | 백준 1018 체스판 다시 칠하기 | 브루트포스 | 한쪽 색만 비교 (CASE), 마지막 시작 위치 누락 (BOUND), 왼쪽 위 8x8만 (LOGIC) |

## 구성

| 파일 | 역할 |
|---|---|
| `src/runner.py` | 코드 실행(OK/TLE/RE), 출력 비교, 정답 출력 캐시 |
| `src/problem.py` | 문제 패키지 로더, 입력 생성·검증 |
| `src/gen_basic.py` | `random`, `edge` 방법 |
| `src/llm.py` | Ollama 클라이언트(JSON 모드), 프롬프트 템플릿, 호출 로그 |
| `src/gen_llm.py` | `llm`, `llm_random`, `hybrid` 방법 (LLM 후보 생성, 결과 피드백) |
| `src/judge.py` | 입력 하나에 대한 판정 (WA/TLE/RE, TLE 재확인), 정답 출력 캐시 |
| `src/minimize.py` | 반례 최소화 |
| `src/diagnose.py` | 원인 진단 (규칙 + LLM 설명) |
| `src/pipeline.py` | `find_counterexample()`, `explain()`(웹용), CLI |
| `eval/run_eval.py` | 설정 파일대로 실험 배치 실행 → `results/raw/*.jsonl` |
| `eval/diag_eval.py` | 원인 진단 평가 (원인 유형 정확도, 버그 줄 적중률, 사람 채점용 표) |
| `tools/make_assignment.py` | 예비 사용 평가 배정표 생성 |
| `configs/` | 실험 설정 (`smoke`, `pilot_hard`, `prompt_v1`/`v2` …) |
| `web/` | Flask 웹: `app.py`(화면·API), `models.py`(SQLite 테이블), `jobs.py`(백그라운드 작업), `templates/`, `static/` |
| `docs/user_study_kit/` | 예비 사용 평가 배정표 |
| `prompts/` | LLM 프롬프트 (버전별 파일) |
| `tools/check_problem.py` | 문제 패키지 점검 |
| `tools/mutate.py` | 변이 생성기: 정답 코드에 실수를 한 군데씩 넣은 버그 생성, 버그별 fail_rate(난이도) 계산 |
| `tools/batch_harness.py` | 한 프로세스에서 여러 입력을 연달아 실행 (변이 평가용) |
| `tools/bench_llm.py` | 로컬 LLM 속도·형식 준수 측정 |
| `docs/interfaces.md` | 문제 패키지·결과 기록·API 형식 |
| `tests/` | 실행기·로더·생성 방법·파이프라인·LLM 클라이언트 테스트, `-m slow`: 모든 문제·버그 실제 실행 |
