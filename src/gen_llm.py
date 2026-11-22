"""LLM 기반 입력 후보 생성: llm, hybrid 방법.

LLM은 후보만 낸다. 후보가 반례인지는 파이프라인이 입력 검증기와 차분 실행으로만 판정한다(생성-검증 분리).
파이프라인은 후보마다 결과(무효/통과)를 ctx.history에 남기고, 다음 라운드 프롬프트에 그 결과를 피드백한다.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator

from . import llm
from .gen_basic import gen_edge, gen_random
from .problem import Problem
from .runner import LANGS

DEFAULT_PROMPT = "gen_v2"
CANDIDATES_PER_ROUND = 5


@dataclass
class Context:
    """파이프라인과 생성기가 함께 쓰는 상태."""
    bug_code: str = ""
    model: str = llm.DEFAULT_MODEL
    max_rounds: int = 3
    prompt_version: str = DEFAULT_PROMPT
    lang: str = "python"                           # 제출 코드 언어 (runner.LANGS 키)
    history: list = field(default_factory=list)   # [(입력, "invalid"|"pass", 이유)]
    source: str = ""                               # 지금 내보내는 후보의 출처: llm | edge | random
    llm_calls: int = 0
    llm_candidates: int = 0
    parse_fail: int = 0
    llm_time: float = 0.0


def normalize_candidate(raw) -> str | None:
    """LLM이 낸 입력 문자열을 실행 가능한 형태로 정리한다."""
    if isinstance(raw, (list, tuple)):
        raw = "\n".join(str(x) for x in raw)
    if not isinstance(raw, (str, int, float)):
        return None
    s = str(raw).replace("\\n", "\n").replace("\r\n", "\n").strip("\n")
    lines = [ln.rstrip() for ln in s.split("\n")]
    s = "\n".join(lines).strip()
    return s + "\n" if s else None


def _feedback(history: list) -> str:
    if not history:
        return ""
    invalid = [(i, why) for i, kind, why in history if kind == "invalid"][-5:]
    passed = [i for i, kind, _ in history if kind == "pass"][-5:]
    parts = ["\n## Previous attempts (do NOT repeat them)"]
    if invalid:
        parts.append("These inputs were INVALID (they break the input format or constraints):")
        parts += [f"- {i!r}  reason: {why}" for i, why in invalid]
    if passed:
        parts.append("These inputs were valid but the student code printed the CORRECT answer, so they are not counterexamples:")
        parts += [f"- {i!r}" for i in passed]
    parts.append("Think about a different suspicious point or a different kind of special case.\n")
    return "\n".join(parts) + "\n"


def build_prompt(problem: Problem, ctx: Context) -> str:
    return llm.render_prompt(ctx.prompt_version, problem=problem.summary, input_format=problem.input_format,
                             example=problem.example_input.strip(), code=ctx.bug_code,
                             feedback=_feedback(ctx.history), lang=LANGS[ctx.lang]["name"],
                             lang_fence=LANGS[ctx.lang]["fence"])


def gen_llm(problem: Problem, budget: int, seed: int = 0, ctx: Context | None = None) -> Iterator[str]:
    """LLM 후보만 사용. 라운드당 5개, 최대 ctx.max_rounds 라운드, budget개를 넘지 않음."""
    ctx = ctx or Context()
    seen: set[str] = set()
    produced = 0
    for rnd in range(ctx.max_rounds):
        if produced >= budget:
            return
        resp = None
        for attempt in range(2):                 # 파싱 실패 시 같은 라운드 1회 재시도
            r = llm.generate_json(build_prompt(problem, ctx), model=ctx.model, prompt_version=ctx.prompt_version,
                                  seed=seed * 1000 + rnd * 10 + attempt)
            ctx.llm_calls += 1
            ctx.llm_time += r.elapsed
            if r.ok:
                resp = r
                break
            ctx.parse_fail += 1
        if resp is None:
            continue
        raw_inputs = resp.data.get("inputs", [])
        if not isinstance(raw_inputs, list):
            raw_inputs = [raw_inputs]
        for raw in raw_inputs[:CANDIDATES_PER_ROUND * 2]:
            cand = normalize_candidate(raw)
            if cand is None or cand in seen:
                continue
            seen.add(cand)
            ctx.llm_candidates += 1
            ctx.source = "llm"
            yield cand
            produced += 1
            if produced >= budget:
                return


def gen_hybrid(problem: Problem, budget: int, seed: int = 0, ctx: Context | None = None) -> Iterator[str]:
    """llm 후보를 최대 budget/4개 먼저, 남은 예산의 절반은 edge, 나머지는 random."""
    ctx = ctx or Context()
    used = 0
    for cand in gen_llm(problem, max(1, budget // 4), seed, ctx):
        yield cand
        used += 1
    rest = budget - used
    n_edge = rest // 2
    ctx.source = "edge"
    for cand in gen_edge(problem, n_edge, seed):
        ctx.source = "edge"
        yield cand
    for cand in gen_random(problem, rest - n_edge, seed):
        ctx.source = "random"
        yield cand


def gen_llm_random(problem: Problem, budget: int, seed: int = 0, ctx: Context | None = None) -> Iterator[str]:
    """전문가 생성기(edge) 없이: llm 후보를 최대 budget/4개 먼저, 나머지는 random."""
    ctx = ctx or Context()
    used = 0
    for cand in gen_llm(problem, max(1, budget // 4), seed, ctx):
        yield cand
        used += 1
    for cand in gen_random(problem, budget - used, seed):
        ctx.source = "random"
        yield cand
