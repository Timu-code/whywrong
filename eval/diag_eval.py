"""원인 진단 평가 (실험 ④): 버그마다 반례를 찾고 → 최소화 → 원인 진단 → 정답 라벨과 비교.

사용:
    python eval/diag_eval.py --model qwen2.5-coder:3b
    python eval/diag_eval.py --model qwen2.5-coder:1.5b --sources repro mut
    python eval/diag_eval.py --summary results/raw/diag_qwen2.5-coder_3b.jsonl.gz   # 요약만 다시 출력 (압축본도 읽음)

- 반례는 edge 방법(결정적, 시드 0)으로 찾는다. 진단 대상은 "찾은 반례"이므로 반례 찾기 방법과는 독립적이다.
- 한 줄 = 버그 1개. 결과: results/raw/diag_<모델>.jsonl (중단 후 다시 실행하면 이어서 돈다)
- 자동 채점: 원인 유형 일치(diag_type == 라벨 bug_type), 버그 줄 적중(라벨 줄 ±1)
- 사람 채점용 표: results/diag_review_<모델>.csv (설명이 원인을 맞게 짚었는지 "맞음/부분/틀림"을 적는 칸).
  이 표에는 정답 원인이 들어 있으므로, 예비 사용 평가를 마치기 전에는 열지 않는다.
- 화면에는 버그별 내용 없이 전체 정확도만 출력한다.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.llm import LLMUnavailable  # noqa: E402
from src.diagnose import PROMPT_VERSION  # noqa: E402
from src.pipeline import find_counterexample  # noqa: E402
from src.problem import _problem_dirs, load_problem_dir  # noqa: E402

KEEP = ("problem", "bug", "found", "fail_status", "cex_size_raw", "cex_size_min", "cex_input",
        "diag_type", "diag_rule", "diag_line", "explanation", "fix_hint", "diag_llm_time", "elapsed")


def safe(name: str) -> str:
    return name.replace(":", "_").replace("/", "_")


def bugs(sources: set[str]) -> list[tuple]:
    out = []
    for d in _problem_dirs():
        p = load_problem_dir(d)
        if p.id == "P00":
            continue
        with open(os.path.join(p.bugs_dir, "labels.csv"), encoding="utf-8") as f:
            out += [(p, r) for r in csv.DictReader(f) if r["source"] in sources]
    return out


def summarize(path: str) -> dict:
    rows = []
    opener = gzip.open if path.endswith(".gz") else open   # 저장소에는 압축본(.jsonl.gz)을 둔다
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if not r.get("error"):
                rows.append(r)
    found = [r for r in rows if r.get("found")]
    if not found:
        print("찾은 반례가 없어 요약할 수 없습니다.")
        return {}
    typed = [r for r in found if r.get("diag_type")]
    s = {
        "bugs": len(rows), "found": len(found),
        "type_acc": sum(r["type_ok"] for r in found) / len(found),
        "type_answered": len(typed) / len(found),
        "rule_decided": sum(1 for r in found if r.get("diag_rule")) / len(found),
        "line_hit": sum(r["line_ok"] for r in found) / len(found),
        "has_explanation": sum(1 for r in found if r.get("explanation")) / len(found),
        "llm_time_mean": sum(r.get("diag_llm_time") or 0 for r in found) / len(found),
    }
    llm_only = [r for r in found if not r.get("diag_rule")]
    if llm_only:
        s["type_acc_llm_only"] = sum(r["type_ok"] for r in llm_only) / len(llm_only)
    by_type: dict[str, list] = {}
    for r in found:
        by_type.setdefault(r["label_type"], []).append(r["type_ok"])
    print(f"\n버그 {s['bugs']}개 중 반례 {s['found']}개에서 진단")
    print(f"  원인 유형 정확도      {s['type_acc']:.1%}   (규칙이 결정 {s['rule_decided']:.0%}, "
          f"LLM만으로 결정한 경우 {s.get('type_acc_llm_only', float('nan')):.1%})")
    print(f"  버그 줄 적중(±1)      {s['line_hit']:.1%}")
    print(f"  설명이 나온 비율      {s['has_explanation']:.1%}")
    print(f"  진단 1회 평균 시간     {s['llm_time_mean']:.1f}초")
    print("  유형별 정확도: " + ", ".join(f"{t} {sum(v)}/{len(v)}" for t, v in sorted(by_type.items())))
    return s


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen2.5-coder:3b")
    ap.add_argument("--sources", nargs="+", default=["repro"], help="repro / mut")
    ap.add_argument("--prompt", default=None, help="진단 프롬프트 (기본: src/diagnose.py의 PROMPT_VERSION)")
    ap.add_argument("--sample", type=int, default=0, help="버그를 무작위로 N개만 (프롬프트 개발용)")
    ap.add_argument("--sample_seed", type=int, default=7)
    ap.add_argument("--out")
    ap.add_argument("--summary", help="이미 있는 결과 파일의 요약만 출력")
    args = ap.parse_args(argv)
    if args.summary:
        summarize(args.summary)
        return 0

    # 기본 프롬프트 결과는 예전 파일 이름 그대로, 다른 프롬프트는 이름 뒤에 _<프롬프트>를 붙인다
    tag = safe(args.model) + (f"_{args.prompt}" if args.prompt and args.prompt != PROMPT_VERSION else "")
    tag += "_" + "_".join(sorted(args.sources)) if args.sources != ["repro"] else ""
    tag += f"_s{args.sample}" if args.sample else ""
    out = args.out or os.path.join(ROOT, "results", "raw", f"diag_{tag}.jsonl")
    review = os.path.join(ROOT, "results", f"diag_review_{tag}.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    os.makedirs(os.path.dirname(review), exist_ok=True)
    done = set()
    if os.path.isfile(out):
        with open(out, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if not r.get("error"):
                    done.add((r["problem"], r["bug"]))
    pool = bugs(set(args.sources))
    if args.sample:
        import random
        pool = random.Random(args.sample_seed).sample(pool, min(args.sample, len(pool)))
    todo = [(p, r) for p, r in pool if (p.id, r["file"]) not in done]
    print(f"[diag {args.model}] 남은 버그 {len(todo)}개 (완료 {len(done)}개) → {out}", flush=True)

    t0 = time.perf_counter()
    for k, (p, lab) in enumerate(todo, 1):
        try:
            rec = find_counterexample(p, os.path.join(p.bugs_dir, lab["file"]), method="edge", budget=200, seed=0,
                                      do_minimize=True, do_diagnose=True, diag_model=args.model,
                                      diag_prompt=args.prompt)
            error = ""
        except LLMUnavailable as e:
            print(f"\n중단: {e}\n같은 명령을 다시 실행하면 이어서 돕니다.", flush=True)
            return 2
        except Exception as e:  # noqa: BLE001
            rec, error = {"problem": p.id, "bug": lab["file"], "found": None}, f"{type(e).__name__}: {e}"[:500]
        row = {k2: rec.get(k2) for k2 in KEEP}
        label_line = int(lab["line"]) if lab.get("line") else None
        row.update(model=args.model, source=lab["source"], label_type=lab["bug_type"], label_line=label_line,
                   type_ok=bool(rec.get("diag_type") and rec.get("diag_type") == lab["bug_type"]),
                   line_ok=bool(label_line and rec.get("diag_line") and abs(rec["diag_line"] - label_line) <= 1),
                   error=error)
        with open(out, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        eta = (time.perf_counter() - t0) / k * (len(todo) - k)
        print(f"  {len(done) + k}/{len(done) + len(todo)} 완료  (남은 시간 약 {eta / 60:.0f}분)", flush=True)

    # 사람 채점용 표 (정답 원인 포함 — 예비 사용 평가 뒤에 열 것)
    labels = {(p.id, r["file"]): r for p, r in pool}
    with open(out, encoding="utf-8") as f, open(review, "w", encoding="utf-8-sig", newline="") as g:
        w = csv.writer(g)
        w.writerow(["problem", "bug", "label_type", "label_note", "diag_type", "diag_line", "explanation", "fix_hint",
                    "judge(맞음/부분/틀림)"])
        for line in f:
            r = json.loads(line)
            if r.get("found"):
                lab = labels.get((r["problem"], r["bug"]), {})
                w.writerow([r["problem"], r["bug"], r["label_type"], lab.get("note", ""), r.get("diag_type"),
                            r.get("diag_line"), r.get("explanation"), r.get("fix_hint"), ""])
    print(f"\n사람 채점용 표: {review}  (정답 원인 포함 — 예비 사용 평가를 마친 뒤에 여세요)")
    summarize(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
