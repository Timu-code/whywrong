"""시스템 정확성 검증 (본 실험 전). 결과는 results/self_check.csv.

사용:
    python tools/self_check.py                 # 전체 (LLM 방법 포함, 30분 안팎)
    python tools/self_check.py --no-llm        # LLM 방법 빼고

검사
  1. false_positive : 정답 코드를 '오답'으로 넣어 모든 방법으로 찾기 → 반례 0건이어야 함
  2. brute_solution : check_problem.py 점검(작은 입력 1,000개 brute = solution, 생성기 검증·결정성·시간·라벨)
  3. reject_invalid : 제약을 어긴 입력 10개 → validate.py가 전부 거부해야 함
  4. known_bug      : 재현 버그(repro_*)를 큰 예산(경계값 → 무작위 각 1,000개)으로 → 반드시 발견
  5. infinite_loop  : 무한 루프 코드 → TLE로 판정되고 파이프라인이 멈추지 않아야 함

csv에는 통과 여부와 숫자만 적는다. 버그 유형·실패 종류·반례는 적지 않는다
(재현 버그가 예비 사용 평가 과제로도 쓰이므로, 평가 전에 이 파일을 봐도 정답이 드러나지 않게).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.pipeline import LLM_METHODS, METHODS, find_counterexample  # noqa: E402
from src.problem import _problem_dirs, gen_input, load_problem_dir, validate_input  # noqa: E402
from tools.check_problem import check  # noqa: E402

OUT = os.path.join(ROOT, "results", "self_check.csv")
LLM_MODEL = "qwen2.5-coder:3b"


def invalid_inputs(p) -> list[tuple[str, str]]:
    """제약을 어긴 입력 10개 (모든 문제에 공통으로 무효인 형태). (이름, 입력)"""
    good = gen_input(p, 0, "random")
    lines = good.rstrip("\n").split("\n")
    first = lines[0].split()
    last = lines[-1].split()

    def with_first(tok):
        return "\n".join([" ".join([tok] + first[1:])] + lines[1:]) + "\n"

    def with_last(tok):
        return "\n".join(lines[:-1] + [" ".join(last[:-1] + [tok])]) + "\n"

    return [
        ("빈 입력", ""),
        ("공백만", "   \n\n"),
        ("첫 값이 문자", with_first("x")),
        ("첫 값 0", with_first("0")),
        ("첫 값 음수", with_first("-5")),
        ("첫 값 10^9", with_first("1000000000")),
        ("마지막 줄 없음", "\n".join(lines[:-1]) + "\n" if len(lines) > 1 else "\n"),
        ("마지막 값이 실수", with_last("1.5")),
        ("마지막 값 10^30", with_last("1" + "0" * 30)),
        ("마지막 값이 문자", with_last("abc")),
    ]


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--fresh", action="store_true", help="이전 결과를 버리고 처음부터")
    args = ap.parse_args(argv)
    methods = [m for m in METHODS if not (args.no_llm and m in LLM_METHODS)]
    t_all = time.perf_counter()
    fields = ["check", "problem", "item", "pass", "detail"]

    # 한 줄씩 바로 저장하고, 다시 실행하면 이미 통과한 항목은 건너뛴다 (중간에 멈춰도 결과가 남게)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    rows: list[dict] = []
    if os.path.isfile(OUT) and not args.fresh:
        with open(OUT, encoding="utf-8-sig") as fh:
            rows = [r for r in csv.DictReader(fh) if r["pass"] == "1"]
    done = {(r["check"], r["problem"], r["item"]) for r in rows}
    with open(OUT, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    if done:
        print(f"이어서 실행: 이미 통과한 항목 {len(done)}개는 건너뜀 (처음부터: --fresh)", flush=True)

    def skip(check_name, problem, item):
        return (check_name, problem, item) in done

    def add(check_name, problem, item, ok, detail=""):
        row = {"check": check_name, "problem": problem, "item": item, "pass": int(bool(ok)), "detail": detail}
        rows.append(row)
        with open(OUT, "a", encoding="utf-8", newline="") as fh:
            csv.DictWriter(fh, fieldnames=fields).writerow(row)
        print(f"[{'OK ' if ok else 'FAIL'}] {check_name} {problem} {item} {detail}", flush=True)

    problems = [load_problem_dir(d) for d in _problem_dirs()]

    # 2. 문제 패키지 점검 (brute = solution 포함)
    for p in problems:
        if skip("brute_solution", p.id, "check_problem (small 1000)"):
            continue
        errs = check(p.path, n_small=1000)
        add("brute_solution", p.id, "check_problem (small 1000)", not errs, " / ".join(e.split("\n")[0] for e in errs)[:300])

    # 3. 제약 위반 입력 거부
    for p in problems:
        if skip("reject_invalid", p.id, "10 inputs"):
            continue
        bad = [name for name, inp in invalid_inputs(p) if validate_input(p, inp)[0]]
        add("reject_invalid", p.id, "10 inputs", not bad, ("통과해 버린 입력: " + ", ".join(bad)) if bad else "10/10 거부")

    # 1. 정답 vs 정답: 거짓 양성 0
    for p in problems:
        for m in methods:
            if skip("false_positive", p.id, m):
                continue
            rec = find_counterexample(p, p.solution, method=m, budget=200, seed=0,
                                      model=LLM_MODEL if m in LLM_METHODS else None)
            add("false_positive", p.id, m, not rec["found"], f"입력 {rec['execs']}개 확인")

    # 4. 알려진 버그(재현 버그) 큰 예산에서 발견
    for p in problems:
        for f in sorted(os.listdir(p.bugs_dir)):
            if not (f.startswith("repro_") and f.endswith(".py")):
                continue
            if skip("known_bug", p.id, f):
                continue
            path = os.path.join(p.bugs_dir, f)
            found, execs = False, 0
            for m in ("edge", "random"):
                rec = find_counterexample(p, path, method=m, budget=1000, seed=0, time_budget=300)
                execs += rec["execs"]
                if rec["found"]:
                    found = True
                    break
            add("known_bug", p.id, f, found, f"입력 {execs}개 확인")

    # 5. 무한 루프 → TLE, 멈추지 않음
    loops = {"입력 전 무한 루프": "while True:\n    pass\n",
             "입력 후 무한 루프": "import sys\ndata = sys.stdin.read()\nwhile True:\n    pass\n"}
    for name, code in loops.items():
        if skip("infinite_loop", (problems[1] if len(problems) > 1 else problems[0]).id, name):
            continue
        fd, path = tempfile.mkstemp(suffix=".py", prefix="selfcheck_")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(code)
        try:
            t0 = time.perf_counter()
            rec = find_counterexample(problems[1] if len(problems) > 1 else problems[0], path, method="random",
                                      budget=20, seed=0)
            sec = time.perf_counter() - t0
            add("infinite_loop", rec["problem"], name, rec["found"] and rec["fail_status"] == "TLE",
                f"{rec['fail_status']}, {sec:.1f}초 만에 끝남")
        finally:
            os.remove(path)

    failed = [r for r in rows if not r["pass"]]
    print(f"\n{len(rows) - len(failed)}/{len(rows)} 통과, {time.perf_counter() - t_all:.0f}초, "
          f"{dt.datetime.now():%Y-%m-%d %H:%M} → {OUT}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
