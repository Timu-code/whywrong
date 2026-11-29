"""예비 사용 평가 배정표 만들기.

사용: python tools/make_assignment.py --subject L --tasks 8 --seed 20261121
      python tools/make_assignment.py --subject L1 --exclude P09/repro_03.py P03/repro_02.py --exclude-problems P01

- 재현 버그(repro) 중에서 서로 다른 문제로 --tasks개를 무작위로 고른다.
- 절반은 도구 사용(tool), 절반은 도구 없이(none), 순서도 무작위.
- docs/user_study_kit/assignment.csv에 쓴다 (테스트용 TEST 행은 유지).
- 수행자가 정답을 미리 보지 않도록, 어떤 버그를 골랐는지는 화면에 출력하지 않는다.
- --exclude(문제/파일)와 --exclude-problems로 수행자가 이미 본 버그·문제를 뺀다(다시 평가할 때).
"""
from __future__ import annotations

import argparse
import csv
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.problem import _problem_dirs, load_problem_dir  # noqa: E402

OUT = os.path.join(ROOT, "docs", "user_study_kit", "assignment.csv")
FIELDS = ["subject", "order", "problem", "bug", "condition"]


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--subject", default="L")
    ap.add_argument("--tasks", type=int, default=8)
    ap.add_argument("--seed", type=int, default=20261121)
    ap.add_argument("--exclude", nargs="*", default=[], help="뺄 버그 (예: P09/repro_03.py)")
    ap.add_argument("--exclude-problems", nargs="*", default=[], help="통째로 뺄 문제 (예: P01)")
    args = ap.parse_args(argv)
    rng = random.Random(args.seed)

    pool = {}
    for d in _problem_dirs():
        p = load_problem_dir(d)
        if p.id == "P00" or p.id in args.exclude_problems:
            continue
        with open(os.path.join(p.bugs_dir, "labels.csv"), encoding="utf-8") as f:
            repro = sorted(r["file"] for r in csv.DictReader(f)
                           if r["source"] == "repro" and f"{p.id}/{r['file']}" not in args.exclude)
        if repro:
            pool[p.id] = repro
    if len(pool) < args.tasks:
        ap.error(f"남은 문제가 {len(pool)}개뿐이라 서로 다른 문제로 과제 {args.tasks}개를 만들 수 없습니다")
    problems = rng.sample(sorted(pool), args.tasks)
    conds = ["tool"] * (args.tasks // 2) + ["none"] * (args.tasks - args.tasks // 2)
    rng.shuffle(conds)
    rows = [{"subject": args.subject, "order": i + 1, "problem": pid, "bug": rng.choice(pool[pid]), "condition": c}
            for i, (pid, c) in enumerate(zip(problems, conds))]

    keep = []
    if os.path.isfile(OUT):
        with open(OUT, encoding="utf-8-sig") as f:
            keep = [r for r in csv.DictReader(f) if r["subject"] != args.subject]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(keep + rows)
    print(f"피험자 {args.subject}: 과제 {len(rows)}개 (도구 사용 {conds.count('tool')}, 미사용 {conds.count('none')}), "
          f"시드 {args.seed} → {OUT}")
    print("어떤 버그인지는 출력하지 않습니다. 수행 전에는 배정표와 labels.csv를 열어 보지 마세요.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
