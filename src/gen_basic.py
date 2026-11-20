"""기준선 입력 생성 방법: random, edge.

방법 인터페이스: generate(problem, budget, seed) -> Iterator[str]
"""
from __future__ import annotations

from typing import Iterator

from .problem import Problem, gen_input


def _seed(seed: int, i: int) -> int:
    return seed * 100000 + i


def gen_random(problem: Problem, budget: int, seed: int = 0) -> Iterator[str]:
    """gen.py --mode random 을 시드를 바꿔 가며 budget개."""
    for i in range(budget):
        yield gen_input(problem, _seed(seed, i), "random")


def gen_edge(problem: Problem, budget: int, seed: int = 0) -> Iterator[str]:
    """small 과 max 를 3:1로 섞어 budget개."""
    for i in range(budget):
        mode = "max" if i % 4 == 3 else "small"
        yield gen_input(problem, _seed(seed, i), mode)
