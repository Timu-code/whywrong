# 새 문제 추가하기

문제 하나는 `problems/` 아래 폴더 하나입니다. 폴더를 만들고 점검 도구를 통과하면 웹 목록과 실험에 자동으로 들어갑니다.
각 파일의 정확한 형식은 [interfaces.md](interfaces.md) 1절에 있습니다.

## 1. 예시 폴더 복사

```
problems/P00_example  →  problems/P11_boj1234_name
```

- 폴더 이름은 `<ID>_<출처와 영문 이름>`입니다. ID는 겹치지 않게 `P11`, `P12` … 순서로 붙입니다.
- `bugs/` 안의 예시 버그 파일과 `_unkilled/`는 지우고 시작합니다.

## 2. 문제 설명과 설정

| 파일 | 할 일 |
|---|---|
| `spec.yaml` | `id`, `title`, `source`(`"백준 1234"` 형식이면 웹에 원문 링크가 붙음), `time_limit`, `input_format`(AI에게 보여 줄 입력 형식), `pitfalls`(흔히 틀리는 포인트) |
| `problem.md` | 입출력 조건과 예제를 **직접 요약**합니다. 문제 원문을 복사하지 않습니다 |

## 3. 정답과 입력 도구

| 파일 | 역할 | 주의 |
|---|---|---|
| `solution.py` | 정답 코드 (저지에서 맞은 코드) | 표준 라이브러리만 사용 |
| `brute.py` | 느려도 확실한 정답 (작은 입력 전용) | `solution.py`를 검산하는 데 씀 |
| `gen.py` | 입력 생성기: `--seed --mode random\|small\|max --max_n` | 같은 인자면 항상 같은 출력 (`random.Random(seed)`만 사용) |
| `validate.py` | 입력 검증기: 맞으면 종료 코드 0, 틀리면 이유를 표준 오류에 쓰고 1 | 줄 수, 정수 여부, 개수, 모든 범위를 검사 |

`validate.py`가 느슨하면 AI가 만든 규칙 위반 입력이 반례로 채택될 수 있습니다. 문제의 모든 제약을 검사하세요.

## 4. 점검

```Shell
python tools/check_problem.py problems/P11_boj1234_name
```

다섯 가지를 확인하고, 모두 통과하면 `ALL OK`를 출력합니다.
1. 생성기 출력이 검증기를 통과하는지
2. 생성기가 같은 인자에 같은 출력을 내는지
3. 작은 입력에서 `brute.py`와 `solution.py`의 답이 같은지
4. 최대 입력에서 `solution.py`가 시간 제한 안에 끝나는지
5. `labels.csv`의 목록과 실제 버그 파일이 맞는지

## 5. 버그 코드 추가

1. **재현 버그:** 흔한 실수를 재현한 코드를 `bugs/repro_01.py`, `repro_02.py` …로 둡니다.
   - **코드에 주석을 넣지 않습니다.** 틀린 이유가 주석에 있으면 AI와 사용자 실험 참가자에게 답이 보입니다.
   - 틀린 이유는 `bugs/labels.csv`의 `note`에 한두 문장으로 씁니다. `bug_type`은 interfaces.md 2절의 원인 유형 코드(BOUND, INIT, CASE, LOGIC, TLE, RTE, IO) 중 하나입니다.
2. **변이 버그와 난이도:** 아래 명령이 정답 코드를 한 군데씩 바꾼 `mut_*.py`를 만들고, 모든 버그의 `fail_rate`(무작위 입력 1,000개 중 틀리는 비율)를 `labels.csv`에 채웁니다.

```Shell
python tools/mutate.py problems/P11_boj1234_name --max 12
```

## 6. 마무리

```Shell
python tools/check_problem.py problems/P11_boj1234_name
python -m pytest -q
python -m src.pipeline --problem P11 --code problems/P11_boj1234_name/bugs/repro_01.py --method hybrid
```

- 마지막 명령으로 반례가 실제로 찾아지는지 확인합니다.
- 웹 서버를 다시 시작하면 문제 목록에 새 문제가 보입니다(`P00`만 목록에서 숨김).
- 보고서의 실험 결과는 P01~P10으로 고정된 것입니다. 새 문제를 넣고 실험을 다시 돌리면 숫자가 달라지므로, 결과를 비교할 때는 문제 목록을 함께 적으세요.
