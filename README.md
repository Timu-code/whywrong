<div align="center">

# WhyWrong

[![CI](https://github.com/Timu-code/whywrong/actions/workflows/ci.yml/badge.svg)](https://github.com/Timu-code/whywrong/actions/workflows/ci.yml) [![license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**알고리즘 과제의 틀린 코드에서, 실행으로 검증된 가장 작은 반례와 틀린 이유를 찾아 주는 도구 (반례 탐정)**

[시연 영상](#시연-영상) · [가장 빨리 써 보기](#가장-빨리-써-보기) · [사용법](#사용법) · [주요 결과](#주요-결과) · [만든 방법](#만든-방법) · [재현](#실험-돌리기와-재현) · [폴더 구성](#폴더-구성)

![결과 화면: 반례 입력, 기대 출력과 실제 출력, AI 추정 원인](docs/screenshots/4_result_ai.png)

</div>

AI(로컬 LLM)는 입력 후보와 원인 설명만 낸다.
반례인지는 정답 코드와 실제로 실행해 비교해서 정한다. 그래서 **AI가 틀려도 반례는 틀리지 않는다.**

- **직접 써 보기:** 내 PC에서 웹을 띄워 코드를 붙여 넣거나, 명령줄(`python -m src.pipeline`)로 돌린다.
- **인터넷 없이:** AI는 [Ollama](https://ollama.com)로 내 PC에서 돌린다. 설치한 모델은 무엇이든 고를 수 있다(실험은 qwen2.5-coder). Ollama가 없어도 무작위·경계값 방법에서 AI 모델을 `AI 쓰지 않음`으로 고르면 동작한다.
- **재현 가능:** `python tools/reproduce.py` 한 줄로 원자료에서 결과 표·그래프를 다시 만든다.
- **범위:** 백준 문제 10개, 틀린 코드 132개. 웹 제출은 Python·C·C++·Java·JavaScript·TypeScript

## 시연 영상

틀린 코드를 붙여 넣고 반례를 찾는 과정 (1분 39초, 소리 없음, AI를 기다리는 시간은 잘라 1.25배로 재생). 그림을 누르면 영상이 열린다.

[![시연 영상: 틀린 코드를 붙여 넣고 찾는 방법과 AI 모델을 고르는 화면](docs/screenshots/demo_thumb.png)](docs/demo.mp4)

## 가장 빨리 써 보기

[Python 3.12](https://www.python.org)를 설치하고 저장소를 받은 뒤, 실행 파일 하나만 실행한다.
처음 한 번은 라이브러리를 설치하고(1~2분), 그다음부터는 바로 웹이 뜨고 브라우저가 `http://127.0.0.1:5000`을 연다.

| 운영체제    | 실행                                                                         |
| ----------- | ---------------------------------------------------------------------------- |
| Windows     | `run.bat` 더블클릭                                                           |
| macOS·Linux | 터미널에서 `./run.sh` (Ubuntu·Debian은 먼저 `sudo apt install python3-venv`) |

1. 문제를 고르고 틀린 코드를 붙여 넣는다.
2. 찾는 방법을 고른다. **AI 없이 바로:** 무작위·경계값을 고르고 AI 모델은 `AI 쓰지 않음`(반례와, 실행으로 확정되는 원인만). **AI까지:** Ollama를 설치하고 `ollama pull qwen2.5-coder:3b`(약 2GB)를 받으면 AI 방법과 원인 설명이 켜진다.
3. 반례(입력, 기대 출력, 실제 출력)와 원인을 본다.

> **주의:** 붙여 넣은 코드는 격리 없이 내 PC에서 그대로 실행된다(파일 읽기·쓰기, 네트워크 접근 모두 가능). 그래서
> - 서버는 내 PC(`127.0.0.1`)에서만 열린다. 주소를 바꿔 다른 사람이 접속할 수 있게 열거나 공개 서버에 올리지 않는다.
> - 남에게 받은 코드는 무엇을 하는지 먼저 읽어 본 뒤에 넣는다.
>
> 여러 사람이 쓰는 서비스로 만들려면 코드 실행을 컨테이너 같은 격리 환경으로 옮기는 일이 먼저다.

## 직접 설치하기

실행 파일 대신 직접 설치하려면 아래처럼 한다.

```
git clone https://github.com/Timu-code/whywrong.git
cd whywrong

# Windows
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q        # 설치 확인
.venv\Scripts\python -m web.app          # 웹 → http://127.0.0.1:5000

# macOS·Linux
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python -m web.app
```

AI 모델은 Ollama로 받는다. 다른 모델도 되며, 웹 선택지에 자동으로 나오고 명령줄은 `--model`로 고른다.

```
ollama pull qwen2.5-coder:3b             # 기본 모델 (실험에는 1.5b, 7b도 썼다)
ollama pull llama3.2:3b                  # 다른 모델 예
```

## 사용법

아래 `python`은 가상환경의 Python이다(Windows `.venv\Scripts\python`, macOS·Linux `.venv/bin/python`).

```
python -m src.pipeline --problem P01 --code problems/P01_boj2559_window/bugs/repro_01.py --method hybrid --minimize --diagnose
```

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

- 반례는 여전히 틀리는 가장 작은 입력으로 줄여서 보여 준다.
- 시간 초과(TLE)·실행 오류(RE)·출력 형식은 실행 결과로 원인을 확정하고, 나머지는 AI가 원인과 의심 줄을 추정한다.
- **AI가 하는 일은 두 가지다:** 입력 만들기(이름에 'AI'가 든 방법)와 원인 설명. 무작위·경계값은 입력을 AI 없이 만들고 원인 설명에만 AI를 쓴다.
- **웹**은 같은 기능에 더해 반례로 실행 따라가기(Python, 줄마다 바뀐 변수), 제출 기록, 예비 사용 평가 모드(`/study/<참가자>/1`)가 있다.
- **제출 언어:** 그 PC에 설치된 컴파일러·런타임만 선택지에 나온다(C·C++은 gcc·g++, Java는 JDK, JavaScript·TypeScript는 Node.js). macOS 기본 컴파일러(clang)에는 `bits/stdc++.h`가 없어 표준 헤더(`<iostream>` 등)를 써야 한다.

<details>
<summary><b>옵션 전체 보기</b></summary>

| 옵션         | 값                                                    | 설명                                        |
| ------------ | ----------------------------------------------------- | ------------------------------------------- |
| `--problem`  | `P00`~`P10` 또는 문제 폴더                            | 문제                                        |
| `--code`     | 파일 경로                                             | 검사할 Python 코드                          |
| `--method`   | `random`(기본), `edge`, `llm`, `llm_random`, `hybrid` | 입력을 만드는 방법 ([방법 5종](#만든-방법)) |
| `--budget`   | 정수(기본 200)                                        | 실행할 입력 수                              |
| `--seed`     | 정수(기본 0)                                          | 같은 시드는 같은 결과                       |
| `--model`    | Ollama 모델 이름                                      | 기본 `qwen2.5-coder:3b`                     |
| `--minimize` |                                                       | 찾은 반례를 줄인다                          |
| `--diagnose` |                                                       | 원인 진단(규칙 + AI 설명)                   |

</details>

## 주요 결과

백준 문제 10개, 틀린 코드 132개, 같은 예산(버그당 입력 200개 또는 60초), 시드 3개, AI 모델 qwen2.5-coder 3B.
문제별 경계값 생성기가 있는 방법(`edge`, `hybrid`)은 모두 100%라, 그것이 **없을 때** AI가 도움이 되는지를 본다.

| 질문                                 | 결과                                                                                                                                                                                      |
| ------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **① AI를 섞으면 반례를 더 잘 찾나?** | 무작위 91.7% → AI + 무작위 93.7%<br>AI만 쓰면 76.3% (규칙을 어긴 입력이 버려짐)<br>→ [`rq1_kill_rate.csv`](results/main/rq1_kill_rate.csv)                                                |
| **② 어떤 버그에서 차이가 나나?**     | 무작위로는 드물게만 틀리는 버그 11개<br>무작위 0% → AI + 무작위 24%<br>→ [`rq2_by_difficulty.csv`](results/main/rq2_by_difficulty.csv)                                                    |
| **③ 모델을 키우면?**                 | 규칙 위반 입력 41%(3B) → 16%(7B), AI 시간은 2.6배<br>→ [`rq3_model_size.csv`](results/main/rq3_model_size.csv)                                                                            |
| **④ AI의 원인 설명은 맞나?**         | 틀린 줄은 50% 적중, 설명이 원인을 맞힌 것은 30개 중 7개<br>→ [`diag_review_qwen2.5-coder_3b.csv`](results/diag_review_qwen2.5-coder_3b.csv)                                               |
| **⑤ 사람에게 도움이 되나?**          | 예비 관찰(개발자 1명, 과제 8개): 도구 없이 4개 모두 포기, 도구로 4개 모두 답<br>반례를 직접 읽은 답은 맞고, 틀린 AI 설명을 따른 답은 틀렸다<br>→ [`user_study.md`](results/user_study.md) |

그래프는 `results/main/`과 `results/extra/`에 있다.

## 한계와 향후 과제

- **천장 효과:** 경계값 생성기가 있으면 모두 100%라 AI의 추가 효과를 볼 수 없었다([`budget_check.md`](results/budget_check.md)).
- **작은 표본:** 어려운 버그 11개, 모델 비교는 버그 30개·시드 1개, 사용 평가는 1명이다.
- **실험 범위:** 실험은 Python 코드와 qwen2.5-coder 한 계열만 썼다.
- **AI 설명:** 아직 믿기 어렵다. 그래서 웹은 반례를 먼저 보여 주고 AI 설명은 "AI 추정"으로 접어 둔다.
- **향후 과제:** 큰 입력이 필요한 버그를 위한 입력 크기 전략, 처음 틀어진 값을 프로그램이 찾아 AI에게 주기, 다른 언어·모델로 실험

## 만든 방법

![반례를 찾는 과정](docs/figures/pipeline.png)

1. **입력 만들기:** 무작위, 문제별 경계값, AI가 코드를 읽고 의심 지점을 겨냥한 입력
2. **규칙 검사:** 문제의 입력 조건(`validate.py`)을 어긴 입력은 버린다
3. **실행 비교:** 정답 코드와 출력이 다르거나 시간 초과·실행 오류면 반례
4. **반례 줄이기:** 여전히 틀리는 가장 작은 입력으로 줄인다
5. **원인 확정·설명:** 실행으로 알 수 있는 원인은 확정하고, 나머지는 AI가 추정한다

| 경계값 생성기 | 방법         | 입력 후보                                           |
| ------------- | ------------ | --------------------------------------------------- |
| 없음          | `random`     | 문제 조건 안의 무작위                               |
| 없음          | `llm`        | AI 입력만 (한 번에 5개, 최대 3번)                   |
| 없음          | `llm_random` | AI 입력을 예산의 1/4까지, 나머지는 무작위           |
| 있음          | `edge`       | 작은 크기·특수한 값, 최대 크기·극단값               |
| 있음          | `hybrid`     | AI 입력 먼저, 남은 예산은 경계값 → 무작위 (웹 기본) |

- **기술:** Python 3.12, Flask + SQLite(웹), Ollama(로컬 AI), pandas·matplotlib(결과), pytest
- **구조 그림:** 모듈·웹·DB 구조는 `docs/figures/`에 있다(원본 HTML은 `docs/figures/src/`, `python docs/figures/export.py`로 PNG).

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
| ⑤ 예비 사용 평가                                          | `results/user_study.md`                                |
| 시스템 정확성 검증                                        | `results/self_check.csv`                               |
| 예산을 줄였을 때 (천장 효과 확인)                         | `results/budget_check.md`                              |
| AI 오류 분석, 프롬프트 개선                               | `results/ai_errors.txt`, `results/prompt_v3.md`        |
| 원인 진단에 실행 기록 넣기 (미채택), AI 없이 의심 줄 찾기 | `results/diag_v4.md`, `results/localize.md`            |

결과 한 줄의 형식은 [docs/interfaces.md](docs/interfaces.md)에 있다.

## 실험 돌리기와 재현

```
# 결과 재현: 원자료에서 표·그래프·검산을 다시 만들고 저장소와 같은지 확인 (AI 필요 없음)
python tools/reproduce.py                 # --full 이면 전체 테스트와 문제 점검까지

# 실험 (끊기면 같은 명령으로 이어서)
python eval/run_eval.py --config configs/exp_main.yaml
python eval/diag_eval.py --model qwen2.5-coder:3b

# 점검
python tools/self_check.py                # 시스템 정확성 검증
python -m pytest -q -m "slow or not slow" # 모든 문제·버그를 실제로 돌리는 느린 테스트 포함 (126개)
```

커밋마다 GitHub Actions가 Windows·Linux·macOS에서 테스트를 돌린다(AI 없이). Windows에서는 재현 스크립트도, Linux·macOS에서는 `run.sh`로 웹 실행까지 확인한다.

## 폴더 구성

```
src/        반례 찾기 엔진: 실행·판정, 입력 생성(방법 5종), AI 호출, 최소화, 원인 진단, 실행 따라가기
web/        웹 화면·API·DB (Flask + SQLite)
eval/       실험 실행, 결과 표·그래프
tools/      문제 점검, 변이 버그 생성, 정확성 검증, 한 줄 재현
problems/   문제 패키지 10개 (+ 예시 P00)
prompts/    AI 프롬프트
configs/    실험 설정
results/    실험 결과
docs/       구조 그림, 화면 캡처, 시연 영상, 형식 문서, 문제 추가 가이드
tests/      테스트
logs/       AI 호출 기록 (저장소에 올리지 않음)
run.bat, run.sh   웹 실행 파일 (Windows / macOS·Linux)
```

## 출처와 라이선스

- **코드:** [MIT](LICENSE)
- **문제:** [Baekjoon Online Judge](https://www.acmicpc.net). 문제 원문의 저작권은 원 출제자와 각 권리자에게 있으며, MIT 라이선스는 이 부분에 적용되지 않는다. `problem.md`는 입출력 조건만 직접 요약했고, 테스트 데이터는 `gen.py`로 만든다.
- **AI 모델:** Qwen2.5-Coder (Alibaba Qwen), Ollama로 로컬 실행
- **글꼴(`web/static/fonts/`):** Pretendard, SIL Open Font License 1.1
