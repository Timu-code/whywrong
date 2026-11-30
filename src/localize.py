"""AI 없이 의심 줄 찾기 (spectrum-based fault localization, Ochiai).

여러 입력으로 코드를 돌려 줄마다 "틀린 실행에서 몇 번, 맞은 실행에서 몇 번 실행됐는지"를 세고,
틀린 실행에서만 자주 실행된 줄을 의심 줄로 꼽는다.

    점수(줄) = 틀린 실행 중 그 줄을 지난 수 / sqrt(전체 틀린 실행 수 × 그 줄을 지난 실행 수)

Python 코드만 지원한다 (줄 기록에 sys.settrace를 씀). 시간 초과로 끝난 실행은 줄 기록이 없어 세지 않는다.
"""
from __future__ import annotations

import math
import os
import subprocess
import sys
import tempfile
import time

from .judge import judge
from .problem import Problem, gen_input, validate_input
from .runner import OK, RE, TLE, Result, _decode

TRACER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_trace.py")


def run_traced(code_path: str, input_str: str, time_limit: float) -> tuple[Result, set[int]]:
    """코드를 실행해 결과와 실행된 줄 번호를 돌려준다. 줄 기록 때문에 느려지므로 시간 제한을 5배(최대 10초)로 준다."""
    time_limit = min(time_limit * 5, 10.0) / 5
    fd, lines_path = tempfile.mkstemp(suffix=".lines")
    os.close(fd)
    try:
        start = time.perf_counter()
        try:
            proc = subprocess.run([sys.executable, "-I", "-S", "-X", "utf8", TRACER, os.path.abspath(code_path), lines_path],
                                  input=input_str.encode("utf-8"), capture_output=True, timeout=time_limit * 5,
                                  env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        except subprocess.TimeoutExpired as e:
            return Result(TLE, _decode(e.stdout), _decode(e.stderr), time.perf_counter() - start), set()
        with open(lines_path) as f:
            lines = {int(x) for x in f.read().split()}
        status = OK if proc.returncode == 0 else RE
        return Result(status, _decode(proc.stdout), _decode(proc.stderr), time.perf_counter() - start), lines
    finally:
        os.remove(lines_path)


def ochiai(spectra: list[tuple[set[int], bool]]) -> list[tuple[int, float]]:
    """(실행된 줄 집합, 틀렸는지) 목록 → [(줄, 점수)] 점수 높은 순 (같으면 앞 줄 먼저)."""
    total_fail = sum(failed for _, failed in spectra)
    if not total_fail:
        return []
    fail, ran = {}, {}
    for lines, failed in spectra:
        for ln in lines:
            ran[ln] = ran.get(ln, 0) + 1
            fail[ln] = fail.get(ln, 0) + int(failed)
    scores = [(ln, fail.get(ln, 0) / math.sqrt(total_fail * ran[ln])) for ln in ran]
    return sorted(scores, key=lambda x: (-x[1], x[0]))


def localize(problem: Problem, bug_path: str, extra_inputs: list[str] = (), n_small: int = 80, n_random: int = 80,
             seed: int = 700000) -> dict:
    """문제 생성기의 작은·무작위 입력(+ 반례 등 extra_inputs)으로 의심 줄 순위를 낸다."""
    inputs = list(extra_inputs)
    inputs += [gen_input(problem, seed + i, "small") for i in range(n_small)]
    inputs += [gen_input(problem, seed + 10000 + i, "random") for i in range(n_random)]
    spectra, skipped = [], 0
    for inp in dict.fromkeys(inputs):              # 같은 입력은 한 번만
        if not validate_input(problem, inp)[0]:
            skipped += 1
            continue
        got = {}

        def traced(path, text, limit):
            res, got["lines"] = run_traced(path, text, limit)
            return res
        v = judge(problem, bug_path, inp, runner=traced)
        if not got.get("lines"):                  # 시간 초과 등으로 줄 기록이 없으면 세지 않는다
            skipped += 1
            continue
        spectra.append((got["lines"], bool(v.fail)))
    ranking = ochiai(spectra)
    return {"ranking": ranking, "runs": len(spectra), "fails": sum(f for _, f in spectra), "skipped": skipped}
