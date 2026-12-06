"""반례 찾기 파이프라인과 CLI.

사용 예:
    python -m src.pipeline --problem P00 --code problems/P00_example/bugs/repro_01.py --method random
    python -m src.pipeline --problem P01 --code bug.py --method hybrid --model qwen2.5-coder:3b --minimize --diagnose

방법
  - 기준선: random(균일 무작위), edge(문제별 경계값 생성기)
  - LLM: llm(LLM 후보만), llm_random(LLM → random, 전문가 생성기 없이), hybrid(LLM → edge → random)
입력 검증 → 차분 실행(src/judge.py)으로만 반례를 판정한다. LLM 시간은 실행 시간 예산(time_budget)에서 빼고 따로 기록한다.
찾은 반례는 선택적으로 최소화(src/minimize.py)하고 원인을 진단(src/diagnose.py)한다.
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time

from . import llm as _llm
from .gen_basic import gen_edge, gen_random
from .gen_llm import DEFAULT_PROMPT, Context, gen_hybrid, gen_llm, gen_llm_random
from .judge import SolutionError, judge, solution_output  # noqa: F401 (solution_output: 다른 도구에서 사용)
from .minimize import input_size, minimize
from .problem import Problem, load_problem, validate_input
from .runner import LANGS, lang_of, prepare

METHODS = {
    "random": lambda p, b, s, ctx: gen_random(p, b, s),
    "edge": lambda p, b, s, ctx: gen_edge(p, b, s),
    "llm": gen_llm,
    "llm_random": gen_llm_random,   # 전문가 생성기 없이: LLM → random
    "hybrid": gen_hybrid,           # 전문가 생성기와 함께: LLM → edge → random
}
LLM_METHODS = {"llm", "llm_random", "hybrid"}


def find_counterexample(problem: Problem | str, bug: str, method: str = "random",
                        budget: int = 200, seed: int = 0, model: str | None = None,
                        time_budget: float = 60.0, on_progress=None, max_rounds: int = 3,
                        prompt: str = DEFAULT_PROMPT, do_minimize: bool = False,
                        do_diagnose: bool = False, diag_model: str | None = None,
                        diag_soft: bool = False, diag_prompt: str | None = None, diag_llm: bool = True) -> dict:
    """오답 코드 bug에 대해 반례를 찾는다. 결과는 docs/interfaces.md의 결과 jsonl 한 줄과 같은 키."""
    if isinstance(problem, str):
        problem = load_problem(problem)
    if method not in METHODS:
        raise ValueError(f"아직 지원하지 않는 방법: {method} (가능: {', '.join(METHODS)})")

    if method in LLM_METHODS and not model:
        model = _llm.DEFAULT_MODEL
    if method not in LLM_METHODS:
        model = None
    with open(bug, encoding="utf-8") as f:
        code = f.read()
    lang = lang_of(bug)
    prepare(bug)                    # 컴파일 언어는 여기서 한 번 컴파일 (실패하면 LLM을 부르기 전에 CompileError)
    ctx = Context(bug_code=code, model=model or _llm.DEFAULT_MODEL, max_rounds=max_rounds, prompt_version=prompt,
                  lang=lang)

    start = time.perf_counter()
    execs = invalid = 0
    rec = {
        "problem": problem.id, "bug": os.path.basename(bug), "method": method,
        "model": model, "seed": seed, "found": False, "first_hit_exec": None,
        "execs": 0, "invalid": 0, "elapsed": 0.0,
        "cex_input": None, "expected": None, "actual": None,
        "cex_size_raw": None, "cex_size_min": None, "fail_status": None,
        "diag_type": None, "llm_calls": 0, "llm_candidates": 0, "parse_fail": 0,
        "llm_time": 0.0, "hit_source": None, "prompt": prompt if method in LLM_METHODS else None,
    }

    for inp in METHODS[method](problem, budget, seed, ctx):
        if time.perf_counter() - start - ctx.llm_time > time_budget:
            break
        ok, reason = validate_input(problem, inp)
        if not ok:
            invalid += 1
            ctx.history.append((inp, "invalid", reason))
            continue
        execs += 1
        v = judge(problem, bug, inp)
        if v.tle_rechecked:
            rec["tle_rechecks"] = rec.get("tle_rechecks", 0) + 1
        if on_progress:
            on_progress(execs + invalid, budget)
        if not v.fail:
            ctx.history.append((inp, "pass", ""))
            continue
        rec.update(found=True, first_hit_exec=execs, cex_input=inp, hit_source=ctx.source or method,
                   expected=v.expected, actual=v.actual, cex_size_raw=input_size(inp), fail_status=v.fail)
        break

    rec.update(execs=execs, invalid=invalid, elapsed=round(time.perf_counter() - start, 3),
               llm_calls=ctx.llm_calls, llm_candidates=ctx.llm_candidates, parse_fail=ctx.parse_fail,
               llm_time=round(ctx.llm_time, 3))

    if rec["found"] and do_minimize:
        if on_progress:
            on_progress(execs + invalid, budget, "minimize")
        m = minimize(problem, bug, rec["cex_input"], rec["fail_status"])
        rec.update(cex_size_min=m["size_min"], minimize_seconds=m["seconds"])
        if m["expected"] is not None:          # 더 작은 반례를 찾았으면 그것을 보여 준다
            rec.update(cex_input_raw=rec["cex_input"], cex_input=m["input"], expected=m["expected"],
                       actual=m["actual"], fail_status=m["fail"])
    elif rec["found"]:
        rec["cex_size_min"] = rec["cex_size_raw"]

    if rec["found"] and do_diagnose:
        from .diagnose import PROMPT_VERSION, TRACE_PROMPTS, diagnose, rule_type
        if on_progress:
            on_progress(execs + invalid, budget, "diagnose")
        trace = ""
        if (diag_prompt or PROMPT_VERSION) in TRACE_PROMPTS and lang == "python":
            # 진단 근거: 최소 반례로 실제 실행한 줄별 기록 (웹의 "실행 따라가기"와 같은 기록이라 함께 돌려준다)
            from .stepper import trace_text, trace_values
            rec["trace"] = trace_values(bug, rec["cex_input"], problem.time_limit)
            trace = trace_text(rec["trace"])
        try:
            d = diagnose(problem, code, rec["cex_input"], rec["expected"], rec["actual"], rec["fail_status"],
                         model=diag_model or model or _llm.DEFAULT_MODEL, lang=LANGS[lang]["name"],
                         trace=trace, use_llm=diag_llm, **({"prompt_version": diag_prompt} if diag_prompt else {}))
        except _llm.LLMUnavailable as e:
            if not diag_soft:
                raise
            # 웹: 찾은 반례는 버리지 않고, 실행 결과로 확정되는 원인(시간 초과·실행 오류·출력 형식)도 남긴 채 AI 설명만 빠졌다고 알린다
            rec["diag_error"] = str(e)
            rt = rule_type(rec["fail_status"], rec["expected"], rec["actual"])
            d = {"type": rt, "rule_type": rt, "line": None, "explanation": "", "fix_hint": "", "llm_time": 0.0}
        rec.update(diag_type=d["type"], diag_rule=d["rule_type"], diag_line=d["line"],
                   explanation=d["explanation"], fix_hint=d["fix_hint"], diag_llm_time=d["llm_time"])
    return rec


def explain(problem_id: str, code_text: str, method: str = "hybrid", model: str | None = None,
            on_progress=None, budget: int = 200, lang: str = "python", ai_diag: bool = True) -> dict:
    """웹·데모용: 코드 문자열을 받아 반례 찾기 → 최소화 → 원인 진단까지 한 번에. lang은 runner.LANGS 키.
    ai_diag=False면 원인 진단에 AI를 쓰지 않는다(실행 결과로 확정되는 원인만). AI가 입력을 만드는 방법에는 쓰지 않는다."""
    problem = load_problem(problem_id)
    fd, path = tempfile.mkstemp(suffix=LANGS[lang]["ext"], prefix="submit_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(code_text)
        rec = find_counterexample(problem, path, method=method, budget=budget, model=model,
                                  on_progress=on_progress, do_minimize=True, do_diagnose=True,
                                  diag_model=model, diag_soft=True, diag_llm=ai_diag)
        if rec["found"] and lang == "python" and "trace" not in rec:   # 진단이 이미 기록을 만들었으면 그대로 쓴다
            # 반례로 실행 따라가기: 줄마다 바뀐 변수 (사용자가 반례를 직접 해석하도록, 실패해도 결과는 그대로)
            from .stepper import trace_values
            rec["trace"] = trace_values(path, rec["cex_input"], problem.time_limit)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    rec["bug"], rec["lang"], rec["ai_diag"] = "submitted", lang, ai_diag
    return rec


TYPE_KO = {"BOUND": "경계값 실수", "INIT": "초기화 실수", "CASE": "특수한 경우 누락", "LOGIC": "조건·계산 실수",
           "TLE": "시간 초과(느린 알고리즘)", "RTE": "실행 중 오류", "IO": "입출력 형식"}


def _print_result(rec: dict) -> None:
    print(f"문제 {rec['problem']} / 코드 {rec['bug']} / 방법 {rec['method']} / 시드 {rec['seed']}")
    print(f"실행 {rec['execs']}회, 무효 입력 {rec['invalid']}개, {rec['elapsed']}초")
    if rec["llm_calls"]:
        print(f"LLM {rec['model']}: 호출 {rec['llm_calls']}회, 후보 {rec['llm_candidates']}개, "
              f"파싱 실패 {rec['parse_fail']}회, {rec['llm_time']}초")
    if not rec["found"]:
        print("이 예산 안에서는 반례를 찾지 못했습니다.")
        return
    print(f"반례 발견 ({rec['fail_status']}) - {rec['first_hit_exec']}번째 실행, 출처 {rec['hit_source']}")
    if rec.get("cex_input_raw"):
        print(f"최소화: 토큰 {rec['cex_size_raw']}개 → {rec['cex_size_min']}개")
    print("----- 입력 -----")
    print(rec["cex_input"].rstrip())
    print("----- 기대 출력 -----")
    print((rec["expected"] or "").rstrip())
    label = "실제 출력" if rec["fail_status"] == "WA" else "오류 내용"
    print(f"----- {label} -----")
    print((rec["actual"] or "").rstrip())
    if rec.get("diag_type"):
        print("----- 원인 진단 -----")
        line = f" ({rec['diag_line']}행)" if rec.get("diag_line") else ""
        print(f"{TYPE_KO.get(rec['diag_type'], rec['diag_type'])}{line}")
        print(rec.get("explanation") or "")
        if rec.get("fix_hint"):
            print(f"힌트: {rec['fix_hint']}")


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="replace")  # cp949 콘솔에서 표시 못 하는 문자로 죽지 않게
    ap = argparse.ArgumentParser(description="오답 코드의 반례를 찾는다.")
    ap.add_argument("--problem", required=True, help="문제 id (예: P00) 또는 문제 폴더")
    ap.add_argument("--code", required=True, help="검사할 파이썬 코드 파일")
    ap.add_argument("--method", default="random", choices=sorted(METHODS))
    ap.add_argument("--budget", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--model", default=None)
    ap.add_argument("--minimize", action="store_true", help="찾은 반례를 최소화")
    ap.add_argument("--diagnose", action="store_true", help="원인 진단(규칙 + LLM 설명)")
    args = ap.parse_args(argv)
    try:
        rec = find_counterexample(args.problem, args.code, args.method, args.budget, args.seed, args.model,
                                  do_minimize=args.minimize, do_diagnose=args.diagnose)
    except _llm.LLMUnavailable as e:
        print(f"오류: {e}")
        return 2
    _print_result(rec)
    return 0


if __name__ == "__main__":
    sys.exit(main())
