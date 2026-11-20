"""반례 찾기 파이프라인과 CLI.

사용 예:
    python -m src.pipeline --problem P00 --code problems/P00_example/bugs/repro_01.py --method random

현재 구현: random, edge 방법 / 입력 검증 / 차분 실행.
예정: llm, hybrid 방법(단계 3~4), 최소화(minimize.py), 원인 진단(diagnose.py).
"""
from __future__ import annotations

import argparse
import os
import sys
import time

from .gen_basic import gen_edge, gen_random
from .problem import Problem, load_problem, run_script, validate_input
from .runner import OK, RE, OutputCache, Result, run, same_output

METHODS = {
    "random": gen_random,
    "edge": gen_edge,
}

_cache = OutputCache()


class SolutionError(RuntimeError):
    """정답 코드가 실패한 경우 (문제 패키지 오류)."""


def _run_inprocess(code_path: str, input_str: str, _time_limit: float) -> Result:
    """신뢰할 수 있는 정답 코드를 같은 프로세스에서 실행 (시간 제한은 적용하지 않음)."""
    t0 = time.perf_counter()
    rc, out, err = run_script(code_path, [], input_str)
    return Result(OK if rc == 0 else RE, out, err, time.perf_counter() - t0)


def solution_output(problem: Problem, input_str: str) -> Result:
    """정답 코드 출력 (캐시 사용)."""
    runner = _run_inprocess if problem.solution_inprocess else None
    return _cache.get(problem.id, problem.solution, input_str, problem.time_limit * 3, runner)


def input_size(input_str: str) -> int:
    """반례 크기 지표: 토큰 수. (최소화 단계에서 문제별 지표로 바꿀 수 있음)"""
    return len(input_str.split())


def find_counterexample(problem: Problem | str, bug: str, method: str = "random",
                        budget: int = 200, seed: int = 0, model: str | None = None,
                        time_budget: float = 60.0, on_progress=None) -> dict:
    """오답 코드 bug에 대해 반례를 찾는다. 결과는 docs/interfaces.md의 결과 jsonl 한 줄과 같은 키."""
    if isinstance(problem, str):
        problem = load_problem(problem)
    if method not in METHODS:
        raise ValueError(f"아직 지원하지 않는 방법: {method} (가능: {', '.join(METHODS)})")

    start = time.perf_counter()
    execs = invalid = 0
    rec = {
        "problem": problem.id, "bug": os.path.basename(bug), "method": method,
        "model": model, "seed": seed, "found": False, "first_hit_exec": None,
        "execs": 0, "invalid": 0, "elapsed": 0.0,
        "cex_input": None, "expected": None, "actual": None,
        "cex_size_raw": None, "cex_size_min": None, "fail_status": None,
        "diag_type": None, "llm_calls": 0, "parse_fail": 0,
    }

    for inp in METHODS[method](problem, budget, seed):
        if time.perf_counter() - start > time_budget:
            break
        ok, _reason = validate_input(problem, inp)
        if not ok:
            invalid += 1
            continue
        execs += 1
        sol = solution_output(problem, inp)
        if sol.status != OK:
            raise SolutionError(f"정답 코드가 실패함 ({sol.status}): {sol.stderr[-300:]}\n입력:\n{inp}")
        res = run(bug, inp, problem.time_limit)
        if res.status == "TLE":
            # CPU가 바쁘면(예: LLM 동시 실행) 정상 코드도 시간 초과가 날 수 있다 → 제한 3배로 한 번 더 확인
            res = run(bug, inp, problem.time_limit * 3)
            rec["tle_rechecks"] = rec.get("tle_rechecks", 0) + 1
        fail = None
        if res.status != OK:
            fail = res.status            # TLE | RE
        elif not same_output(sol.stdout, res.stdout, problem.compare):
            fail = "WA"
        if on_progress:
            on_progress(execs + invalid, budget)
        if fail:
            rec.update(found=True, first_hit_exec=execs, cex_input=inp,
                       expected=sol.stdout, actual=res.stdout if fail == "WA" else res.stderr[-500:],
                       cex_size_raw=input_size(inp), fail_status=fail)
            break

    rec.update(execs=execs, invalid=invalid, elapsed=round(time.perf_counter() - start, 3))
    return rec


def _print_result(rec: dict) -> None:
    print(f"문제 {rec['problem']} / 코드 {rec['bug']} / 방법 {rec['method']} / 시드 {rec['seed']}")
    print(f"실행 {rec['execs']}회, 무효 입력 {rec['invalid']}개, {rec['elapsed']}초")
    if not rec["found"]:
        print("이 예산 안에서는 반례를 찾지 못했습니다.")
        return
    print(f"반례 발견 ({rec['fail_status']}) - {rec['first_hit_exec']}번째 실행")
    print("----- 입력 -----")
    print(rec["cex_input"].rstrip())
    print("----- 기대 출력 -----")
    print((rec["expected"] or "").rstrip())
    label = "실제 출력" if rec["fail_status"] == "WA" else "오류 내용"
    print(f"----- {label} -----")
    print((rec["actual"] or "").rstrip())


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="replace")  # cp949 콘솔에서 표시 못 하는 문자로 죽지 않게
    ap = argparse.ArgumentParser(description="오답 코드의 반례를 찾는다.")
    ap.add_argument("--problem", required=True, help="문제 id (예: P00) 또는 문제 폴더")
    ap.add_argument("--code", required=True, help="검사할 파이썬 코드 파일")
    ap.add_argument("--method", default="random", choices=sorted(METHODS))
    ap.add_argument("--budget", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--model", default=None)
    args = ap.parse_args(argv)
    rec = find_counterexample(args.problem, args.code, args.method, args.budget, args.seed, args.model)
    _print_result(rec)
    return 0


if __name__ == "__main__":
    sys.exit(main())
