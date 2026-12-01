"""원인 진단: 규칙으로 확실한 경우를 먼저 판정하고, LLM이 원인 유형·줄·설명을 쓴다.

규칙 (확실한 것만 결론)
  - 실패 유형이 TLE → TLE
  - RE이고 오류가 IndexError/KeyError/RecursionError/ZeroDivisionError/ValueError 등 → RTE
  - WA인데 기대 출력과 실제 출력의 토큰이 같고 줄 구성만 다름 → IO
규칙 결과가 있으면 그것을 최종 유형으로 쓰고(LLM이 다르게 말해도), LLM 설명은 함께 보여 준다.
"""
from __future__ import annotations

import re

from . import llm
from .problem import Problem

PROMPT_VERSION = "diag_v2"   # v1은 예시 JSON의 "..."를 작은 모델이 그대로 베껴 씀
TYPES = ("BOUND", "INIT", "CASE", "LOGIC", "TLE", "RTE", "IO")
PROMPT_TOKENS = {"diag_v3": 600, "diag_v3b": 600}   # v3는 "trace"를 먼저 쓰므로 생성 토큰을 더 준다
TRACE_PROMPTS = {"diag_v4"}   # 반례로 실제 실행한 기록(src/stepper.py)을 프롬프트에 넣는 버전 (Python만)
_RTE_ERRORS = ("IndexError", "KeyError", "RecursionError", "ZeroDivisionError", "ValueError",
               "TypeError", "AttributeError", "UnboundLocalError", "NameError", "MemoryError")


def rule_type(fail_status: str, expected: str, actual: str) -> str | None:
    if fail_status == "TLE":
        return "TLE"
    if fail_status == "RE":
        if any(e in (actual or "") for e in _RTE_ERRORS):
            return "RTE"
        return "RTE"
    if fail_status == "WA" and expected is not None and actual is not None:
        if expected.split() == actual.split() and expected.strip() != actual.strip():
            return "IO"
    return None


def _is_placeholder(text: str) -> bool:
    """'...', '<...>', 빈 문자열처럼 내용이 없는 답인지."""
    t = (text or "").strip()
    return not t.replace(".", "").replace("…", "").strip() or t.startswith("<") or "반드시 한국어로" in t


def _has_hangul(text: str) -> bool:
    return any("가" <= ch <= "힣" for ch in text or "")


def _numbered(code: str) -> str:
    return "\n".join(f"{i:>3}| {line}" for i, line in enumerate(code.split("\n"), 1))


def _clip(s: str, n: int = 600) -> str:
    s = s or ""
    return s if len(s) <= n else s[:n] + "\n…(생략)"


def diagnose(problem: Problem, code: str, cex_input: str, expected: str, actual: str, fail_status: str,
             model: str = llm.DEFAULT_MODEL, use_llm: bool = True, lang: str = "Python",
             prompt_version: str = PROMPT_VERSION, trace: str = "") -> dict:
    """{"type", "rule_type", "line", "explanation", "fix_hint", "llm_type", "llm_time"}

    trace: 반례 입력으로 실행한 기록(stepper.trace_text). TRACE_PROMPTS 버전에서만 쓰인다."""
    rt = rule_type(fail_status, expected, actual)
    out = {"type": rt, "rule_type": rt, "line": None, "explanation": "", "fix_hint": "", "llm_type": None,
           "llm_time": 0.0}
    if not use_llm:
        return out
    hint = f"\nNote: an automatic check already classified this as {rt}.\n" if rt else ""
    prompt = llm.render_prompt(prompt_version, lang=lang, problem=problem.summary, code=_numbered(code),
                               input=_clip(cex_input), expected=_clip(expected), actual=_clip(actual),
                               status=fail_status, rule_hint=hint, trace=trace or "(no trace available)")
    r = None
    for attempt in range(2):            # 내용 없는 답("...")이거나 한국어가 아니면 한 번 다시 요청
        r = llm.generate_json(prompt, model=model, prompt_version=prompt_version, temperature=0.2 + 0.3 * attempt,
                              seed=attempt, num_predict=PROMPT_TOKENS.get(prompt_version, 400))
        out["llm_time"] = round(out["llm_time"] + r.elapsed, 3)
        exp0 = str(r.data.get("explanation", "")) if r.ok else ""
        if r.ok and not _is_placeholder(exp0) and _has_hangul(exp0):
            break
    if r.ok:
        t = str(r.data.get("type", "")).upper().strip()
        out["llm_type"] = t if t in TYPES else None
        line = r.data.get("line")
        if isinstance(line, str):
            m = re.search(r"\d+", line)
            line = int(m.group()) if m else None
        out["line"] = line if isinstance(line, int) and line > 0 else None
        exp, hint = str(r.data.get("explanation", "")).strip(), str(r.data.get("fix_hint", "")).strip()
        out["explanation"] = "" if _is_placeholder(exp) else exp
        out["fix_hint"] = "" if _is_placeholder(hint) else hint
    out["type"] = rt or out["llm_type"]
    return out
