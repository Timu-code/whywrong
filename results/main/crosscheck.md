# 교차 검산 기록 (2026-11-28)

`eval/summarize.py`(pandas)가 만든 표의 숫자를, 별도 스크립트 `eval/crosscheck.py`(표준 라이브러리만 사용)로 결과 파일에서 다시 계산해 비교했다.

- 입력: `results/raw/exp_main.jsonl.gz`(1,980줄), `exp_model_1_5b.jsonl.gz`(264줄), `exp_model_7b.jsonl.gz`(60줄), 오류 줄 0, 코드 태그 `exp-main`
- 명령: `python eval/summarize.py results/raw/exp_main.jsonl.gz results/raw/exp_model_1_5b.jsonl.gz results/raw/exp_model_7b.jsonl.gz --out results/main`

| 항목 | `summarize.py` 표 | 다시 계산한 값 | 일치 |
|---|---|---|---|
| random 발견율 (시드 0·1·2 → 평균) | 0.9167 ± 0.0000 (`rq1_kill_rate.csv`) | 0.9167, 0.9167, 0.9167 → 0.9167 ± 0.0000 | O |
| llm (3B) 발견율 | 0.7626 ± 0.0286 | 0.7424, 0.8030, 0.7424 → 0.7626 ± 0.0286 | O |
| llm_random (3B) 발견율 | 0.9369 ± 0.0036 | 0.9318, 0.9394, 0.9394 → 0.9369 ± 0.0036 | O |
| 어려움 구간 llm_random (3B) | 0.2424 (`rq2_by_difficulty.csv`) | 8 / 33 = 0.2424 | O |
| 어려움 구간 random | 0.0 | 0 / 33 = 0.0 | O |
| 재현 버그 random | 0.7333 (`by_source.csv`) | 66 / 90 = 0.7333 | O |
| 7B llm 무효 입력 비율 (공통 30개) | 0.1594 (`rq3_model_size.csv`) | 0.1594 | O |
| 1.5B·3B llm 발견율 (공통 30개) | 0.80, 0.80 | 0.80, 0.80 | O |

표준편차는 시드별 발견율의 모표준편차(ddof=0)다.

## 검산하면서 확인한 것

- **어려움 구간(11개)의 구성:** TLE 3, LOGIC 3, RTE 2, BOUND 2, INIT 1. AI 방법(`llm`, `llm_random`)이 찾은 어려움 버그는 서로 다른 4개(INIT 1, LOGIC 3)이고, **TLE 3개는 AI 방법이 하나도 찾지 못했다**(큰 입력이 필요한데 AI는 작은 입력만 만들도록 지시함). 난이도 기준이 무작위 입력이라 TLE 버그가 "어려움"으로 분류되는 점은 한계로 적는다(그래프는 그대로 둔다).
- **최소화 표(`minimize.csv`):** 본 실험은 최소화를 켜지 않아 `cex_size_min`이 원래 크기와 같다. 최소화 효과는 실험 ④(원인 진단 평가, 최소화를 켬) 결과로 보고한다.
- **천장 효과:** `edge`와 `hybrid`는 모든 시드·버그에서 100%라 차이를 비교할 수 없다.
