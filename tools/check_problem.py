"""문제 패키지 점검 도구.

사용:
    python tools/check_problem.py problems/P00_example
    python tools/check_problem.py --all            # problems/ 아래 전부
    python tools/check_problem.py problems/P01_x --n 300

점검 항목:
  1. gen.py의 random/small/max 출력이 validate.py를 통과하는가
  2. gen.py가 결정적인가 (같은 인자 → 같은 출력)
  3. small 입력 N개에서 brute.py와 solution.py의 출력이 같은가
  4. max 입력에서 solution.py가 시간 제한 안에 끝나는가
  5. bugs/labels.csv의 파일 목록이 실제 파일과 맞는가
모두 통과하면 ALL OK, 하나라도 실패하면 종료 코드 1.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.problem import PROBLEMS_DIR, gen_input, load_problem_dir, run_script, validate_input  # noqa: E402
from src.runner import OK, run, same_output  # noqa: E402


def check(path: str, n_small: int = 1000, n_validate: int = 30) -> list[str]:
    p = load_problem_dir(path)
    errors: list[str] = []

    # 1. 생성기 출력 검증
    for mode in ("random", "small", "max"):
        for s in range(n_validate):
            inp = gen_input(p, s, mode)
            ok, why = validate_input(p, inp)
            if not ok:
                errors.append(f"[validate] mode={mode} seed={s}: {why}")
                break

    # 2. 결정성
    for mode in ("random", "small", "max"):
        if gen_input(p, 12345, mode) != gen_input(p, 12345, mode):
            errors.append(f"[deterministic] mode={mode}: 같은 시드에서 출력이 다름")

    # 3. brute == solution (둘 다 신뢰할 수 있는 코드라 같은 프로세스에서 실행; solution_inprocess=false면 별도 프로세스)
    for s in range(n_small):
        inp = gen_input(p, s, "small")
        if p.solution_inprocess:
            ra, oa, ea = run_script(p.brute, [], inp)
            rb, ob, eb = run_script(p.solution, [], inp)
            a_ok, b_ok = ra == 0, rb == 0
        else:
            a, b = run(p.brute, inp, p.time_limit * 5), run(p.solution, inp, p.time_limit * 3)
            a_ok, b_ok, oa, ob, ea, eb = a.status == OK, b.status == OK, a.stdout, b.stdout, a.stderr, b.stderr
        if not (a_ok and b_ok):
            errors.append(f"[brute/solution] seed={s}: 실행 실패 brute_ok={a_ok} solution_ok={b_ok} {(ea or eb)[-200:]}\n입력:\n{inp}")
            break
        if not same_output(oa, ob, p.compare):
            errors.append(f"[brute/solution] seed={s}: 출력 다름 brute={oa.strip()!r} solution={ob.strip()!r}\n입력:\n{inp}")
            break

    # 4. 최대 입력 시간
    for s in range(3):
        inp = gen_input(p, s, "max")
        r = run(p.solution, inp, p.time_limit)
        if r.status != OK:
            errors.append(f"[time] max seed={s}: 정답 코드가 {r.status} ({r.elapsed:.2f}s)")
            break

    # 5. 라벨 파일
    labels = os.path.join(p.bugs_dir, "labels.csv")
    if os.path.isfile(labels):
        with open(labels, encoding="utf-8") as f:
            listed = {row["file"] for row in csv.DictReader(f)}
        actual = {f for f in os.listdir(p.bugs_dir) if f.endswith(".py")}
        if listed != actual:
            errors.append(f"[labels] 라벨에만 있음: {sorted(listed - actual)}, 파일만 있음: {sorted(actual - listed)}")
    return errors


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="replace")  # cp949 콘솔에서 표시 못 하는 문자로 죽지 않게
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--n", type=int, default=1000, help="brute/solution 비교 횟수")
    args = ap.parse_args(argv)
    paths = args.paths
    if args.all:
        paths = sorted(os.path.join(PROBLEMS_DIR, d) for d in os.listdir(PROBLEMS_DIR)
                       if os.path.isfile(os.path.join(PROBLEMS_DIR, d, "spec.yaml")))
    if not paths:
        ap.error("문제 폴더를 지정하거나 --all 을 쓰세요")
    failed = False
    for path in paths:
        errs = check(path, args.n)
        name = os.path.basename(os.path.normpath(path))
        if errs:
            failed = True
            print(f"{name}: FAIL")
            for e in errs:
                print("  - " + e.replace("\n", "\n    "))
        else:
            print(f"{name}: ALL OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
