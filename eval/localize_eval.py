"""AI 없이 의심 줄 찾기(src/localize.py)를 실험 ④와 같은 재현 버그 30개에서 평가하고 AI 진단과 비교한다.

    python eval/localize_eval.py          # results/localize.csv, results/localize.md

- 정답 줄은 labels.csv의 line, AI가 지목한 줄은 실험 ④ 원자료(results/raw/diag_qwen2.5-coder_3b.jsonl.gz)의 diag_line.
- 적중 기준은 실험 ④와 같이 정답 줄 ±1줄. 의심 줄 찾기는 비관적 순위(같은 점수의 줄은 모두 앞에 있다고 봄)가 1위인지, 3위 안인지 센다.
- 입력: 실험 ④의 반례 + 문제 생성기의 작은 입력 80개 + 무작위 입력 80개 (시드 700000번대, 실험과 겹치지 않음).
"""
import csv
import gzip
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src.localize import localize  # noqa: E402
from src.problem import load_problem  # noqa: E402

DIAG = os.path.join(ROOT, "results", "raw", "diag_qwen2.5-coder_3b.jsonl.gz")


def near(line, label):
    return bool(line and label and abs(line - label) <= 1)


def main() -> int:
    with gzip.open(DIAG, "rt", encoding="utf-8") as f:
        diag = [json.loads(line) for line in f]
    rows, t0 = [], time.perf_counter()
    for i, d in enumerate(diag, 1):
        p = load_problem(d["problem"])
        bug = os.path.join(p.bugs_dir, d["bug"])
        loc = localize(p, bug, extra_inputs=[d["cex_input"]] if d.get("cex_input") else [])
        rank = loc["ranking"]
        top = [ln for ln, _ in rank[:3]]
        label = d.get("label_line")
        tie = sum(1 for _, s in rank if rank and s == rank[0][1])
        # 비관적 순위: 정답 줄(±1) 중 가장 높은 점수와 같거나 높은 줄의 수. 같은 점수끼리는 이득을 주지 않는다
        # (모든 줄이 모든 실행에서 지나가면 전부 같은 점수라, "앞 줄이 1위" 식으로 세면 의미가 없다).
        hit_scores = [s for ln, s in rank if near(ln, label)]
        prank = sum(1 for _, s in rank if s >= max(hit_scores)) if hit_scores else None
        row = {"problem": d["problem"], "bug": d["bug"], "type": d["label_type"], "label_line": label,
               "ai_line": d.get("diag_line"), "ai_hit": near(d.get("diag_line"), label),
               "sbfl_top1": top[0] if top else None, "label_rank": prank,
               "sbfl_hit1": prank is not None and prank <= 1, "sbfl_hit3": prank is not None and prank <= 3,
               "top1_ties": tie, "lines_ranked": len(rank),
               "runs": loc["runs"], "fails": loc["fails"], "skipped": loc["skipped"]}
        rows.append(row)
        print(f"{i:>2}/{len(diag)} {d['problem']} {d['bug']:<12} {d['label_type']:<5} 정답 {label}  "
              f"AI {row['ai_line']}{'✓' if row['ai_hit'] else ' '}  의심 {top}{'✓' if row['sbfl_hit1'] else ''}"
              f"  (실행 {loc['runs']}, 틀림 {loc['fails']})", flush=True)

    with open(os.path.join(ROOT, "results", "localize.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    n = len(rows)
    usable = [r for r in rows if r["fails"]]

    def pct(k, rs=rows):
        return f"{sum(r[k] for r in rs)}/{len(rs)} ({100 * sum(r[k] for r in rs) / max(len(rs), 1):.0f}%)"
    both = sum(r["ai_hit"] or r["sbfl_hit1"] for r in rows)
    lines = [
        "# AI 없이 의심 줄 찾기 (spectrum-based fault localization)",
        "",
        "실험 ④와 같은 재현 버그 30개. 적중 = 정답 줄 ±1줄. 의심 줄 찾기는 틀린 실행이 하나라도 있어야 순위를 내고, "
        "같은 점수인 줄이 여럿이면 모두 정답 줄보다 앞에 있다고 보고 센다(비관적 순위).",
        "",
        "| 방법 | 줄 적중 |",
        "|---|---|",
        f"| AI 원인 진단 (qwen2.5-coder:3b, 실험 ④) | {pct('ai_hit')} |",
        f"| 의심 줄 찾기 1위 (같은 점수 줄이 없을 때만) | {pct('sbfl_hit1')} |",
        f"| 의심 줄 찾기 상위 3개 안 | {pct('sbfl_hit3')} |",
        f"| 둘 중 하나라도 (AI 또는 의심 줄 1위) | {both}/{n} ({100 * both / n:.0f}%) |",
        "",
        f"- 틀린 실행을 얻은 버그 {len(usable)}/{n}개. 버그당 평균 실행 {sum(r['runs'] for r in rows) / n:.0f}번, "
        f"걸린 시간 {time.perf_counter() - t0:.0f}초.",
        "",
        "| 유형 | 버그 | AI | 의심 줄 1위 | 의심 줄 상위 3 |",
        "|---|---|---|---|---|",
    ]
    for t in sorted({r["type"] for r in rows}):
        rs = [r for r in rows if r["type"] == t]
        lines.append(f"| {t} | {len(rs)} | {sum(r['ai_hit'] for r in rs)} | {sum(r['sbfl_hit1'] for r in rs)} | "
                     f"{sum(r['sbfl_hit3'] for r in rs)} |")
    lines += ["", "버그별 결과: `results/localize.csv`"]
    with open(os.path.join(ROOT, "results", "localize.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines[4:10]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
