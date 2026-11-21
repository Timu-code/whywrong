"""반례 최소화: 찾은 반례보다 작으면서 여전히 틀리는 입력을 찾는다.

방법 (명세서 6.2)
  1. 크기 s = 1, 2, 3, 4, 5, 6, 8, 10, 12, 16 순서로
  2. 크기마다 gen.py의 small 모드(작은 값) → random 모드로 시드 30개씩 만들어 판정
  3. 처음으로 틀리는 크기에서 가장 작은(토큰 수 기준) 입력을 채택하고 멈춘다
  4. 원래 반례보다 크면 원래 반례를 그대로 쓴다
TLE 반례는 큰 입력이 필요하므로 최소화하지 않는다.
"""
from __future__ import annotations

import time

from .judge import judge
from .problem import Problem, gen_input, validate_input

SIZES = (1, 2, 3, 4, 5, 6, 8, 10, 12, 16)
SEED_BASE = 700000          # 실험(0~2) · 난이도 측정(900000번대)과 겹치지 않게


def input_size(input_str: str) -> int:
    """반례 크기 지표: 토큰 수."""
    return len(input_str.split())


def minimize(problem: Problem, bug_path: str, cex_input: str, fail_status: str,
             tries_per_size: int = 30, time_cap: float = 30.0) -> dict:
    """{"input", "expected", "actual", "fail", "size_raw", "size_min", "tries", "seconds"}"""
    t0 = time.perf_counter()
    best = {"input": cex_input, "expected": None, "actual": None, "fail": fail_status,
            "size_raw": input_size(cex_input), "size_min": input_size(cex_input), "tries": 0}
    if fail_status == "TLE":
        best["seconds"] = 0.0
        return best
    tries = 0
    for s in SIZES:
        if time.perf_counter() - t0 > time_cap:
            break
        found_here = None
        for mode in ("small", "random"):
            for t in range(tries_per_size):
                inp = gen_input(problem, SEED_BASE + s * 1000 + (0 if mode == "small" else 500) + t, mode, max_n=s)
                if input_size(inp) >= best["size_min"]:
                    continue
                ok, _ = validate_input(problem, inp)
                if not ok:
                    continue
                tries += 1
                v = judge(problem, bug_path, inp)
                if v.fail and v.fail != "TLE":
                    if found_here is None or input_size(inp) < input_size(found_here["input"]):
                        found_here = {"input": inp, "expected": v.expected, "actual": v.actual, "fail": v.fail}
            if found_here:
                break
        if found_here:
            best.update(found_here, size_min=input_size(found_here["input"]))
            break
    best["tries"] = tries
    best["seconds"] = round(time.perf_counter() - t0, 3)
    return best
