"""로컬 LLM 속도·형식 준수 측정 (docs/hw_bench.md 기록용).

사용:
    python tools/bench_llm.py --models qwen2.5-coder:1.5b qwen2.5-coder:3b --runs 3
    python tools/bench_llm.py --problem P00 --bug repro_01.py --models qwen2.5-coder:7b --runs 2

프롬프트는 실험과 같은 기본 프롬프트(gen_v2)를 쓴다.
측정: 호출 1회 시간, 생성 토큰 수, JSON 파싱 성공, 유효 입력 수(validate 통과), 반례 적중 수(실제로 출력이 다른 입력).
첫 호출은 모델을 메모리에 올리는 시간이 포함되므로 따로 표시한다(warm-up).
"""
from __future__ import annotations

import argparse
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.gen_llm import DEFAULT_PROMPT  # noqa: E402
from src.llm import generate_json, render_prompt  # noqa: E402
from src.pipeline import solution_output  # noqa: E402
from src.problem import load_problem, validate_input  # noqa: E402
from src.runner import OK, run, same_output  # noqa: E402


def score_inputs(problem, bug_path, inputs):
    valid = hits = 0
    for raw in inputs:
        if not isinstance(raw, str):
            continue
        inp = raw.replace("\\n", "\n")
        if not inp.endswith("\n"):
            inp += "\n"
        ok, _ = validate_input(problem, inp)
        if not ok:
            continue
        valid += 1
        sol = solution_output(problem, inp)
        res = run(bug_path, inp, problem.time_limit)
        if res.status != OK or (sol.status == OK and not same_output(sol.stdout, res.stdout, problem.compare)):
            hits += 1
    return valid, hits


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--problem", default="P00")
    ap.add_argument("--bug", default="repro_01.py")
    ap.add_argument("--models", nargs="+", default=["qwen2.5-coder:1.5b", "qwen2.5-coder:3b", "qwen2.5-coder:7b"])
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args(argv)

    p = load_problem(args.problem)
    bug_path = os.path.join(p.bugs_dir, args.bug)
    with open(bug_path, encoding="utf-8") as f:
        code = f.read()
    prompt = render_prompt(DEFAULT_PROMPT, problem=p.summary, input_format=p.input_format,
                           example=p.example_input.strip(), code=code, feedback="")

    print(f"문제 {p.id} / 버그 {args.bug} / 반복 {args.runs}회 (첫 호출은 warm-up으로 별도 표시)")
    print("| 모델 | warm-up(초) | 평균(초) | 토큰/초 | JSON 성공 | 유효 입력 | 반례 적중 |")
    print("|---|---|---|---|---|---|---|")
    for model in args.models:
        times, tps, parsed, valid_total, hit_total, n_inputs = [], [], 0, 0, 0, 0
        warm = None
        for i in range(args.runs + 1):
            r = generate_json(prompt, model=model, prompt_version=DEFAULT_PROMPT, seed=i)
            if i == 0:
                warm = r.elapsed
                continue
            times.append(r.elapsed)
            if r.eval_count and r.elapsed:
                tps.append(r.eval_count / r.elapsed)
            if r.ok:
                parsed += 1
                inputs = r.data.get("inputs", []) or []
                n_inputs += len(inputs)
                v, h = score_inputs(p, bug_path, inputs)
                valid_total += v
                hit_total += h
        avg = statistics.mean(times) if times else float("nan")
        tok = statistics.mean(tps) if tps else float("nan")
        print(f"| {model} | {warm:.1f} | {avg:.1f} | {tok:.1f} | {parsed}/{args.runs} | "
              f"{valid_total}/{n_inputs} | {hit_total}/{valid_total} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
