# WhyWrong

[![tests](https://github.com/Timu-code/whywrong/actions/workflows/tests.yml/badge.svg)](https://github.com/Timu-code/whywrong/actions/workflows/tests.yml)

알고리즘 문제의 오답 코드에서 **실행으로 검증된 최소 반례**와 **틀린 이유**를 찾아 주는 도구다. 입력 후보는 무작위·경계값 생성과 로컬 LLM(Ollama)으로 만든다.

![결과 화면: 반례 입력, 기대 출력과 실제 출력, AI 추정 원인](docs/screenshots/4_result_ai.png)

## 개요

| 단계 | 내용 |
|---|---|
| 후보 생성 | 무작위, 문제별 경계값, LLM이 코드의 의심 지점을 보고 만든 입력 |
| 입력 검증 | 문제별 `validate.py`로 제약을 어긴 입력 제거 (LLM이 만든 입력 포함) |
| 차분 실행 | 오답 코드와 정답 코드를 같은 입력으로 실행해 출력 다름(WA), 시간 초과(TLE), 실행 오류(RE)를 반례로 판정 |
| 최소화 | 여전히 틀리는 가장 작은 입력으로 축소 |
| 원인 진단 | 실패 유형 규칙 + LLM 설명 (원인 유형: BOUND, INIT, CASE, LOGIC, TLE, RTE, IO) |
| 웹 | 코드 제출 → 진행 상황 → 반례·원인 표시, 제출 기록, 예비 사용 평가 |

**방법:** 문제별 경계값 생성기(`edge`)에는 문제를 아는 사람의 지식이 들어 있으므로, 그런 생성기가 없을 때와 있을 때로 나눠 비교한다.

| 상황 | 방법 | 입력 후보 |
|---|---|---|
| 전문가 생성기 없음 | `random` | 문제 제약 안의 균일 무작위 |
| | `llm` | LLM 입력만 (라운드당 5개, 최대 3라운드) |
| | `llm_random` | LLM 입력을 예산의 1/4까지, 나머지는 `random` |
| 전문가 생성기 있음 | `edge` | 작은 크기·특수한 값과 최대 크기·극단값 |
| | `hybrid` | LLM 입력 먼저, 남은 예산은 `edge` → `random` |

**평가:** 같은 실행 예산(200회 또는 60초)에서의 반례 발견율과 난이도별 발견율, LLM 무효 입력 비율, 원인 진단 정확도를 비교한다.

## 시작하기

Python 3.12가 필요하다. 명령은 저장소 최상위 폴더에서 실행한다.

```
git clone https://github.com/Timu-code/whywrong.git
cd whywrong
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt

.venv\Scripts\python -m pytest -q        # 설치 확인
.venv\Scripts\python -m web.app          # 웹 → http://127.0.0.1:5000
```

> **주의:** 제출한 코드는 이 PC에서 그대로 실행된다(시간 제한만 있고 메모리 제한·격리는 없음). 서버는 이 PC(`127.0.0.1`)에서만 접속되게 열리며, 다른 사람이 접속할 수 있게 공개하지 않는다.

LLM 방법과 원인 진단에는 [Ollama](https://ollama.com)가 필요하다.
```
ollama pull qwen2.5-coder:3b
ollama pull qwen2.5-coder:1.5b           # 모델 크기 비교용
ollama pull qwen2.5-coder:7b             # 모델 크기 비교용
```
웹의 AI 모델 선택지에는 위 세 모델과 함께, 이 PC의 Ollama에 설치된 다른 모델(예: `ollama pull llama3.2:3b`)도 자동으로 나온다. 실험은 qwen2.5-coder로만 했다.

## 사용법

아래 `python`은 `.venv\Scripts\python`을 뜻한다.

```
# 반례 찾기
python -m src.pipeline --problem P00 --code problems/P00_example/bugs/repro_01.py --method random
python -m src.pipeline --problem P01 --code problems/P01_boj2559_window/bugs/repro_01.py --method hybrid --minimize --diagnose

# 실험 (끊기면 같은 명령으로 이어서 실행)
python eval/run_eval.py --config configs/exp_main.yaml
powershell -ExecutionPolicy Bypass -File tools\run_configs.ps1 prompt_v3   # 여러 설정을 차례로 (밤새 실행용)
python eval/diag_eval.py --model qwen2.5-coder:3b

# 결과 재현 (한 줄): 원자료 → 표·그래프·검산·그림을 다시 만들고 저장소와 같은지 확인, AI 필요 없음
python tools/reproduce.py               # --full 이면 전체 테스트와 문제 점검까지

# 결과 표·그래프 (위 재현 스크립트가 아래를 차례로 부른다)
python eval/summarize.py results/raw/exp_main.jsonl.gz results/raw/exp_model_1_5b.jsonl.gz results/raw/exp_model_7b.jsonl.gz --out results/main
python eval/crosscheck.py                # 표의 숫자를 따로 다시 계산해 검산

# 점검
python tools/self_check.py               # 시스템 정확성 검증
python tools/check_problem.py --all      # 문제 패키지 점검
python -m pytest -q -m "slow or not slow"   # 모든 문제·버그를 실제로 돌리는 테스트 포함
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

**웹:** Python, C, C++, Java(클래스 이름 `Main`), JavaScript, TypeScript 코드를 낼 수 있고(기본 Python), 그 PC에 설치된 언어만 선택지에 나온다. Python 코드는 결과 화면에서 "반례로 실행 따라가기"로 반례 입력에서 줄마다 바뀐 변수를 볼 수 있다. 예비 사용 평가는 `/study/<참가자>/1`에서 하고, 결과는 `/study/export`에서 내려받는다.

## 실험과 결과 파일

설정은 `configs/`, 결과는 `results/`에 있다. 본 실험은 태그 `exp-main`의 코드로 돌렸다.

| 실험 | 설정 | 결과 파일 |
|---|---|---|
| ①② 방법 비교, 유형·난이도별 | `exp_main` | `raw/exp_main.jsonl.gz` → `rq1_kill_rate.csv`, `rq2_by_type.csv`, `rq2_by_difficulty.csv` |
| ③ AI 모델 크기 | `exp_model_1_5b`, `exp_model_7b` | `raw/exp_model_*.jsonl.gz` → `rq3_model_size.csv` |
| ④ 원인 진단 정확도 | `eval/diag_eval.py` | `raw/diag_qwen2.5-coder_3b.jsonl.gz` → `diag_review_qwen2.5-coder_3b.csv` (설명 채점) |
| 시스템 정확성 검증 | `tools/self_check.py` | `self_check.csv` |
| 예산을 줄였을 때 (천장 효과 확인) | `eval/run_eval.py`, 예산 5·10·20 | `budget_check.md`, `raw/budget_check.jsonl.gz` |
| AI 생성 오류 분석 | `eval/ai_errors.py` (본 실험 AI 호출 기록) | `ai_errors.txt` |
| 입력 생성 프롬프트 개선 재측정 (gen_v3 채택, gen_v4 미채택) | `prompt_v3`, `prompt_v3_s12`, `prompt_v4` | `prompt_v3.md`, `raw/prompt_v3*.jsonl.gz`, `raw/prompt_v4.jsonl.gz` |
| 원인 진단에 실행 기록 넣기 (diag_v4, 미채택) | `eval/diag_eval.py --prompt diag_v4` | `diag_v4.md`, `raw/diag_qwen2.5-coder_3b_diag_v4.jsonl.gz` → `diag_review_qwen2.5-coder_3b_diag_v4.csv` |
| AI 없이 의심 줄 찾기 (실험 ④와 비교) | `eval/localize_eval.py` | `localize.md`, `localize.csv` |
| 추가 그래프 (프롬프트 개선, 원인 설명 채점) | `eval/extra_figures.py` | `extra/*.png` |
| 예비 사용 평가 | 웹 `/study/<참가자>/1` | `user_study.csv`, `user_study.md` |

예비 실험 설정도 `configs/`에 남겨 두었다: `smoke`(동작 확인), `timing`(실행 시간 측정), `prompt_v1`·`prompt_v2`(입력 생성 프롬프트 비교), `pilot_hard`(어려운 버그 예비 실험). 구조 그림은 `docs/figures/`(`docs/make_figures.py`로 생성), 화면 캡처는 `docs/screenshots/`에 있다.

커밋을 올릴 때마다 GitHub Actions가 테스트와 재현 스크립트를 자동으로 돌린다(`.github/workflows/tests.yml`, AI 없이).

결과 한 줄의 형식은 [docs/interfaces.md](docs/interfaces.md)에 있다. 본 실험 결과는 gzip으로 압축해 두었고 `summarize.py`가 그대로 읽는다.

## 문제와 버그

백준 문제 10개마다 재현 버그 3개(흔한 실수를 사람이 재현)와 변이 버그(정답 코드에 실수를 한 군데씩 자동으로 넣음)를 둔다. 평가 버그는 재현 30개 + 변이 102개 = 132개다.

| ID | 문제 | 유형 | 재현 버그 |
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

| 문제 폴더 `problems/<ID>_<이름>/` | 내용 |
|---|---|
| `problem.md`, `spec.yaml` | 문제 요약·예제, 시간 제한·출처 |
| `solution.py`, `brute.py` | 정답, 작은 입력용 단순 풀이 |
| `gen.py`, `validate.py` | 입력 생성기, 입력 검증기 |
| `bugs/` | 오답 코드와 `labels.csv`(원인 유형, 틀린 줄, 난이도) |

새 문제를 추가하는 방법은 [docs/add_problem.md](docs/add_problem.md)에 있다.

출처: [Baekjoon Online Judge](https://www.acmicpc.net). 문제 원문의 저작권은 원 출제자와 각 권리자에게 있다. `problem.md`는 입출력 조건만 직접 요약한 것이고, 테스트 데이터는 `gen.py`로 직접 만든다.

## 구성

```
src/
  runner.py  judge.py                    코드 실행, 판정
  problem.py                             문제 패키지 로더, 입력 생성·검증
  gen_basic.py  gen_llm.py  llm.py       방법 5종, LLM 호출
  minimize.py  diagnose.py               반례 최소화, 원인 진단
  pipeline.py                            반례 찾기 전체 흐름, CLI
  stepper.py  _trace_values.py          반례로 실행 따라가기 (줄마다 바뀐 변수, 웹 결과 화면·진단 실험 diag_v4)
  localize.py  _trace.py                 AI 없이 의심 줄 찾기 (원인 진단과 비교하는 추가 실험)
eval/         실험 실행, 원인 진단 평가, 결과 표·그래프, 추가 분석(AI 오류, 의심 줄 찾기, 추가 그래프)
tools/        문제 점검, 변이 버그 생성, 정확성 검증, 한 줄 재현, LLM 속도 측정, 여러 실험 차례로 실행
web/          웹 화면·API·DB, 글꼴(Pretendard, SIL OFL 1.1)
problems/     문제 패키지
prompts/      LLM 프롬프트
configs/      실험 설정
results/      본 실험 결과 표·그래프(main/), 추가 실험 결과(extra/ 등), 원자료(raw/)
docs/         형식 문서, 문제 추가 가이드, 구조 그림, 화면 캡처, 예비 사용 평가 배정표
tests/        테스트
```
