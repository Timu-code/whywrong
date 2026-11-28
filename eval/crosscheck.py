"""교차 검산: summarize.py와 독립적으로(pandas 없이) 본 실험 결과 파일에서 숫자를 다시 계산한다.

사용: python eval/crosscheck.py   (결과는 results/main/crosscheck.md에 옮겨 적는다)
"""
import gzip
import sys
import json
import statistics as st
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
R = "results/raw/"


def rows(name):
    with gzip.open(R + name, "rt", encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


main = rows("exp_main.jsonl.gz")
m15 = rows("exp_model_1_5b.jsonl.gz")
m7 = rows("exp_model_7b.jsonl.gz")
allrows = main + m15 + m7
print("rows", len(main), len(m15), len(m7), "errors", sum(1 for r in allrows if r.get("error")))


def seed_rates(rs):
    by = defaultdict(list)
    for r in rs:
        by[r["seed"]].append(bool(r["found"]))
    return {s: sum(v) / len(v) for s, v in sorted(by.items())}


out = []
# 1. random 전체 발견율 (시드별 → 평균)
for m in ["random", "llm", "llm_random", "edge", "hybrid"]:
    sr = seed_rates([r for r in main if r["method"] == m])
    out.append((f"[1] {m} 시드별 발견율", {k: round(v, 4) for k, v in sr.items()},
                f"평균 {st.mean(sr.values()):.4f}, 표준편차(ddof=0) {st.pstdev(sr.values()):.4f}"))

# 2. 어려움 구간 발견율 (3B)
for m in ["random", "llm", "llm_random"]:
    rs = [r for r in main if r["method"] == m and r["difficulty"] == "hard"]
    out.append((f"[2] 어려움 {m}", f"{sum(r['found'] for r in rs)}/{len(rs)}", f"{sum(r['found'] for r in rs) / len(rs):.4f}"))
hard_bugs = {(r["problem"], r["bug"]): r["bug_type"] for r in main if r["difficulty"] == "hard"}
types = defaultdict(int)
for t in hard_bugs.values():
    types[t] += 1
out.append(("[2] 어려움 버그 수와 유형", len(hard_bugs), dict(types)))
found_hard = defaultdict(set)
for r in main:
    if r["difficulty"] == "hard" and r["found"] and r["method"] in ("llm", "llm_random"):
        found_hard[r["method"]].add((r["problem"], r["bug"], r["bug_type"]))
out.append(("[2] llm_random이 찾은 어려움 버그(유형)", sorted(t for _, _, t in found_hard["llm_random"]), ""))

# 3. 재현 버그에서 random 발견율
rs = [r for r in main if r["method"] == "random" and r["bug_source"] == "repro"]
out.append(("[3] 재현 버그 random", f"{sum(r['found'] for r in rs)}/{len(rs)}", f"{sum(r['found'] for r in rs) / len(rs):.4f}"))

# 4. 모델 비교: 모든 모델에 공통인 (방법, 문제, 버그, 시드)만
ai = [r for r in allrows if r["method"] in ("llm", "hybrid")]
models_per = defaultdict(set)
for r in ai:
    models_per[(r["method"], r["problem"], r["bug"], r["seed"])].add(r["model"])
common = {k for k, v in models_per.items() if len(v) == 3}
for model in ["qwen2.5-coder:1.5b", "qwen2.5-coder:3b", "qwen2.5-coder:7b"]:
    rs = [r for r in ai if r["model"] == model and r["method"] == "llm" and (r["method"], r["problem"], r["bug"], r["seed"]) in common]
    inv = sum(r["invalid"] for r in rs) / sum(r["llm_candidates"] for r in rs)
    out.append((f"[4] llm {model} (공통 {len(rs)}개)", f"발견율 {sum(r['found'] for r in rs) / len(rs):.4f}", f"무효 입력 비율 {inv:.4f}"))

for a, b, c in out:
    print(a, "|", b, "|", c)
