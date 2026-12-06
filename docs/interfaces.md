# 인터페이스 (고정)

> 형식을 바꾸면 이미 돌린 실험 결과와 비교가 깨지므로, 바꿀 때는 팀 전체에 알린다.

## 1. 문제 패키지

```
problems/<ID>_<영문이름>/
├─ problem.md      # 문제 요약(원문 복사 금지), 입출력 형식, 제약, 예제
├─ spec.yaml       # 메타데이터 (아래)
├─ solution.py     # 정답 (저지에서 맞은 코드)
├─ brute.py        # 단순한 정답 (small 입력 전용)
├─ gen.py          # 입력 생성기
├─ validate.py     # 입력 검증기
└─ bugs/
   ├─ repro_01.py  # 흔한 실수를 재현한 코드
   ├─ mut_0001.py  # 변이 버그 (tools/mutate.py가 생성)
   ├─ _unkilled/   # 어떤 방법으로도 안 잡힌 변이 (평가 제외)
   └─ labels.csv
```

### spec.yaml
```yaml
id: P01
title: 문제 제목
source: "백준 0000 (변형)"
tags: [two_pointer, sorting]
time_limit: 2.0            # 초. 제출 코드에 적용, 정답 코드 기준 넉넉하게
compare: exact             # exact | float(1e-6)
small_max_n: 6             # gen.py --mode small 에 넘기는 max_n
random_max_n: 20           # gen.py --mode random 에 넘기는 max_n
input_format: |
  첫 줄 n (1 ≤ n ≤ 100000) …
pitfalls: [n=1, 모두 같은 값]   # 흔히 틀리는 포인트 (채점 참고)
solution_inprocess: true   # 정답 코드를 같은 프로세스에서 실행(빠름). 깊은 재귀가 필요하면 false
```

### gen.py
- `python gen.py --seed <정수> --mode random|small|max --max_n <정수>` → 입력 한 개를 표준 출력으로.
- **같은 인자면 항상 같은 출력.** `random.Random(seed)` 인스턴스만 쓴다(전역 `random.seed` 대신).
- `random`: 제약 안 무작위(n은 1~max_n) / `small`: 작은 n, 작은 값 범위(같은 값·특수한 경우가 자주 나오게) / `max`: 최대 크기·극단값 (max_n 무시).
- 그래프·격자 문제는 항상 제약을 지키는 입력을 만든다(연결성, 시작점 등).
- 같은 프로세스에서 실행되므로 `sys.exit()`·전역 상태 변경을 하지 않는다.

### validate.py
- 입력을 표준 입력으로 받아 유효하면 종료 코드 0, 아니면 이유를 표준 오류에 쓰고 종료 코드 1.
- 줄 수, 정수 여부, 개수, 모든 범위를 검사한다.

### solution.py / brute.py / 제출 코드
- 표준 입력 → 표준 출력. **표준 라이브러리만** 사용(제출 코드는 `python -I -S`로 실행).
- `solution.py`와 `brute.py`는 `solution_inprocess: true`이면 같은 프로세스에서 실행되므로, `threading.stack_size`나 `os._exit` 같은 프로세스 수준 조작을 하지 않는다.

### bugs/labels.csv
```
file,source,bug_type,operator,line,note,fail_rate
repro_01.py,repro,INIT,,7,최댓값을 0으로 초기화해 모든 원소가 음수일 때 0을 출력함,
mut_0001.py,mut,BOUND,cmp_boundary,12,"< → <=",0.034
```
- `source`: `repro`(흔한 실수를 사람이 재현) | `mut`(자동 변이). 실제 제출 오답은 수집하지 않는다.
- `bug_type`: 아래 원인 유형 코드
- `operator`: 변이 연산자 이름(변이 버그만)
- `note`: 틀린 이유 한두 문장(재현 버그는 필수, 실험 ④ 채점 기준)
- **버그 코드 파일(`repro_*`, `mut_*`)에는 주석을 넣지 않는다.** 틀린 이유를 주석으로 쓰면 LLM과 사용자 실험 피험자에게 정답이 노출된다. 설명은 `labels.csv`의 `note`에만 쓴다(`tests/test_mutate.py`가 검사).
- `fail_rate`: 무작위 입력 1,000개 중 실패 비율(tools/mutate.py가 채움). 쉬움 > 0.1, 보통 0.01~0.1, 어려움 < 0.01

## 2. 원인 유형 코드

| 코드    | 유형            | 예                                   |
| ------- | --------------- | ------------------------------------ |
| `BOUND` | 경계/off-by-one | `range(n-1)`, `<` ↔ `<=`             |
| `INIT`  | 초기화 오류     | 최솟값을 0으로 초기화                |
| `CASE`  | 특수 경우 누락  | n=1, 모두 같은 값, 빈 입력, 음수     |
| `LOGIC` | 조건·연산 오류  | 비교 방향, 잘못된 갱신식             |
| `TLE`   | 시간 복잡도     | 이중 루프, 메모이제이션 누락         |
| `RTE`   | 런타임 에러     | 인덱스 범위, 재귀 깊이, 0으로 나누기 |
| `IO`    | 입출력 형식     | 출력 형식, 공백·줄바꿈               |

## 3. 코드 인터페이스

```python
# src/runner.py
run(code_path, input_str, time_limit) -> Result(status, stdout, stderr, elapsed)   # status: OK | TLE | RE
same_output(expected, actual, compare="exact") -> bool

# src/problem.py
load_problem("P00") -> Problem        # .id .title .summary .time_limit .compare .solution .bugs_dir …
list_problems() -> [(id, title), ...]
gen_input(problem, seed, mode, max_n=None) -> str
validate_input(problem, input_str) -> (bool, reason)

# 방법 (src/gen_basic.py, src/gen_llm.py)
generate(problem, budget, seed) -> Iterator[str]   # 입력 후보를 하나씩. budget개를 넘지 않음

# src/llm.py
installed_models() -> [이름, ...]   # Ollama에 설치된 글쓰기 모델 (임베딩 모델 제외, 크기순). 웹의 모델 선택지

# src/stepper.py (웹 결과 화면: 반례로 실행 따라가기, Python만)
trace_values(code_path, input_str, time_limit=2.0, max_steps=80) -> {"steps": [{"line", "code", "changes"}], "total", "cut", "error"} | None
trace_text(trace, max_steps=40) -> str   # 진단 프롬프트용 짧은 기록 ("단계. line N: 바뀐 변수"). diag_v4 실험에서만 씀

# src/diagnose.py
diagnose(problem, code, cex_input, expected, actual, fail_status, model, lang="Python",
         prompt_version="diag_v2", trace="") -> {"type", "rule_type", "line", "explanation", "fix_hint", "llm_type", "llm_time"}

# src/localize.py (추가 실험: AI 없이 의심 줄 찾기)
localize(problem, bug_path, extra_inputs=()) -> {"ranking": [(줄, 점수), ...], "runs", "fails", "skipped"}

# src/pipeline.py
find_counterexample(problem, bug_path, method, budget=200, seed=0, model=None,
                    time_budget=60.0, on_progress=None) -> dict   # 아래 결과 한 줄과 같은 키
explain(problem_id, code_text, method, model, on_progress=None, budget=200, lang="python", ai_diag=True) -> dict
    # 웹용: 반례 찾기 → 최소화 → 원인 진단. ai_diag=False면 진단에 AI를 쓰지 않음(웹의 'AI 쓰지 않음').
    # 결과에 ai_diag가 붙는다. AI가 꺼져 있으면 diag_error가 붙고, 실행으로 확정되는 원인(diag_rule)은 그대로 남는다
```

## 4. 결과 jsonl (한 줄 = 버그 1개 × 방법 1개 × 모델 1개 × 시드 1개, `eval/run_eval.py`가 씀)

```json
{"problem":"P01","bug":"mut_0007.py","method":"hybrid","model":"qwen2.5-coder:3b","seed":0,
 "found":true,"first_hit_exec":14,"execs":14,"invalid":3,"elapsed":21.4,"cex_input":"…",
 "cex_size_raw":37,"cex_size_min":null,"fail_status":"WA","diag_type":null,
 "llm_calls":2,"llm_candidates":7,"parse_fail":0,"llm_time":18.2,"hit_source":"llm",
 "bug_source":"mut","bug_type":"BOUND","operator":"cmp_boundary","fail_rate":"0.0040","difficulty":"hard",
 "git_tag":"exp-main","pc":"B-laptop","config":"exp_main_B","error":"","time":"2026-12-04T23:10:05"}
```
- `fail_status`: `WA` | `TLE` | `RE` (못 찾으면 null)
- `execs`: 실제로 실행한 입력 수(유효 입력), `invalid`: 검증기에서 거부된 입력 수
- `llm_calls`·`llm_candidates`·`parse_fail`·`llm_time`: LLM 방법에서만 0이 아님. `llm_time`은 실행 시간 예산(`time_budget`)에서 제외
- `hit_source`: 반례를 찾은 입력의 출처 (`llm` | `edge` | `random`) — `hybrid`에서 어느 단계가 찾았는지 분석용
- `cex_size_raw`/`cex_size_min`: 입력 토큰 수 (최소화 전/후)
- `bug_source`·`bug_type`·`operator`·`fail_rate`·`difficulty`: `labels.csv`에서 복사
- `error`: 비어 있지 않으면 그 조합은 실행 오류 → 집계에서 제외
- 출력 원문(`expected`, `actual`)은 용량 때문에 저장하지 않는다 (CLI에서는 보여 줌)

## 5. LLM 호출 로그 (`logs/llm_calls.jsonl`, 커밋하지 않음)
시각, 모델, 프롬프트 버전, 프롬프트 원문, 응답 원문, 소요 시간, 파싱 성공 여부.

## 6. 웹 API
| 메서드·주소                                       | 내용                                                           |
| ------------------------------------------------- | -------------------------------------------------------------- |
| `GET /api/problems`                               | 문제 목록                                                      |
| `POST /api/submit`                                | `{problem_id, code, method, model}` → `{job_id}`               |
| `GET /api/jobs/<id>`                              | `{status, done, total}` 또는 `{status: "done", result: {...}}` |
| `POST /api/study/start`, `POST /api/study/answer` | 사용자 실험 과제 시작·제출 시각 기록                           |
| `GET /study/export`                               | 사용자 실험 기록 csv                                           |
