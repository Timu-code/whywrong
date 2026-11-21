"""판정: 입력 하나에 대해 오답 코드가 정답 코드와 다르게 동작하는지 (WA / TLE / RE / 통과).

파이프라인(src/pipeline.py)과 최소화(src/minimize.py)가 같은 판정을 쓰도록 여기에 모았다.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from .problem import Problem, run_script
from .runner import OK, RE, OutputCache, Result, run, same_output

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


@dataclass
class Verdict:
    fail: str | None      # None(통과) | "WA" | "TLE" | "RE"
    expected: str         # 정답 출력
    actual: str           # 오답 코드 출력 (TLE/RE면 표준 오류 끝부분)
    tle_rechecked: bool = False


def judge(problem: Problem, bug_path: str, input_str: str, runner=None) -> Verdict:
    """input_str에서 bug_path가 틀리는지 판정한다. runner는 테스트에서 바꿔 끼우기 위한 것."""
    runner = runner or run
    sol = solution_output(problem, input_str)
    if sol.status != OK:
        raise SolutionError(f"정답 코드가 실패함 ({sol.status}): {sol.stderr[-300:]}\n입력:\n{input_str}")
    res = runner(bug_path, input_str, problem.time_limit)
    rechecked = False
    if res.status == "TLE":
        # CPU가 바쁘면(예: LLM 동시 실행) 정상 코드도 시간 초과가 날 수 있다 → 제한 3배로 한 번 더 확인
        res = runner(bug_path, input_str, problem.time_limit * 3)
        rechecked = True
    if res.status != OK:
        return Verdict(res.status, sol.stdout, res.stderr[-500:], rechecked)
    if not same_output(sol.stdout, res.stdout, problem.compare):
        return Verdict("WA", sol.stdout, res.stdout, rechecked)
    return Verdict(None, sol.stdout, res.stdout, rechecked)
