"""본 실험 AI 호출 기록에서 무효 입력을 다시 검증해 이유를 유형별로 센다 (보고서 7.4절).

    python eval/ai_errors.py ../실험기록/exp_main_llm_calls.jsonl --model qwen2.5-coder:3b
    python eval/ai_errors.py logs/llm_calls.jsonl --prompt gen_v3          # 프롬프트 개선 재측정

호출 기록(logs/llm_calls.jsonl)에는 AI 답 원문만 있으므로, 입력을 꺼내 문제별 validate.py로 다시 검사한다.
기록은 용량이 커서 커밋하지 않는다. 본 실험 기록은 저장소 밖 ../실험기록/에 보관했다.
"""
import argparse
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.gen_llm import normalize_candidate  # noqa: E402
from src.problem import load_problem, validate_input  # noqa: E402

# validate.py가 내는 이유 문구 → 유형
KINDS = [
    ("개수 불일치", re.compile(r"개수|!= ?[A-Z]|길이")),
    ("값 범위 위반", re.compile(r"범위")),
    ("줄 수·형식 오류", re.compile(r"줄 수|정수|형식|문자|비어|빈 ")),
]


def kind_of(reason: str) -> str:
    for name, pat in KINDS:
        if pat.search(reason):
            return name
    return "기타"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--model", default="qwen2.5-coder:3b")
    ap.add_argument("--prompt", help="프롬프트 버전만 (예: gen_v2, gen_v3). 생략하면 전부")
    ap.add_argument("--per-problem", type=int, default=10**6, help="문제마다 검사할 호출 수 (기본: 전부)")
    a = ap.parse_args(argv)

    seen = collections.Counter()
    total = invalid = 0
    kinds = collections.Counter()
    by_problem = collections.defaultdict(lambda: [0, 0])
    examples = collections.defaultdict(list)
    reasons = collections.Counter()
    with open(a.log, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if "prompt" not in r or "response" not in r:
                continue                      # 연결 실패·없는 모델 기록(답이 없는 줄)
            m = re.search(r"^# (P\d\d)\.", r["prompt"], re.M)
            if (r["model"] != a.model or not m or seen[m.group(1)] >= a.per_problem
                    or (a.prompt and r.get("prompt_version") != a.prompt)):
                continue
            pid = m.group(1)
            try:
                inputs = json.loads(r["response"]).get("inputs") or []
            except (ValueError, AttributeError):
                continue                      # 파싱 실패는 따로 센다(보고서의 파싱 실패율)
            seen[pid] += 1
            prob = load_problem(pid)
            for raw in inputs:
                inp = normalize_candidate(raw)
                if inp is None:
                    continue
                total += 1
                by_problem[pid][0] += 1
                ok, reason = validate_input(prob, inp)
                if ok:
                    continue
                invalid += 1
                by_problem[pid][1] += 1
                k = kind_of(reason)
                kinds[k] += 1
                reasons[reason.split(":")[0]] += 1
                # 대표 사례: 유형마다 문제가 겹치지 않게 최대 4개
                if len(examples[k]) < 4 and pid not in {e[0] for e in examples[k]}:
                    examples[k].append((pid, inp.strip(), reason))

    print(f"모델 {a.model}, 호출 {sum(seen.values())}개, 입력 {total}개 중 무효 {invalid}개 ({100 * invalid / max(total, 1):.1f}%)")
    for k, n in kinds.most_common():
        print(f"  {k}: {n} ({100 * n / max(invalid, 1):.0f}%)")
    print("문제별 무효율:", {p: f"{100 * b / max(t, 1):.0f}%" for p, (t, b) in sorted(by_problem.items())})
    print("이유 문구 상위:", reasons.most_common(12))
    for k, ex in examples.items():
        print(f"\n[{k}]")
        for pid, inp, reason in ex:
            print(f"  {pid} | {inp!r} | {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
