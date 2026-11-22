"""문제 패키지 로더.

문제 패키지 형식은 docs/interfaces.md 참고.
problems/<ID>_<이름>/ 아래에 problem.md, spec.yaml, solution.py, brute.py, gen.py, validate.py, bugs/
"""
from __future__ import annotations

import io
import os
import re
import sys
import threading
from dataclasses import dataclass, field

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBLEMS_DIR = os.path.join(ROOT, "problems")


@dataclass
class Problem:
    id: str
    title: str
    path: str
    time_limit: float = 2.0
    compare: str = "exact"
    small_max_n: int = 8
    random_max_n: int = 20
    tags: list = field(default_factory=list)
    pitfalls: list = field(default_factory=list)
    source: str = ""
    summary: str = ""
    input_format: str = ""
    # 정답 코드를 같은 프로세스에서 실행할지(빠름). 깊은 재귀·스레드 스택 조작이 필요한 문제는 false.
    solution_inprocess: bool = True

    def file(self, name: str) -> str:
        return os.path.join(self.path, name)

    @property
    def solution(self) -> str:
        return self.file("solution.py")

    @property
    def brute(self) -> str:
        return self.file("brute.py")

    @property
    def gen(self) -> str:
        return self.file("gen.py")

    @property
    def validator(self) -> str:
        return self.file("validate.py")

    @property
    def source_url(self) -> str:
        """source가 '백준 <번호>'이면 원문 문제 주소 (웹 화면의 출처 표시용). 아니면 빈 문자열."""
        m = re.fullmatch(r"백준 (\d+)", self.source.strip())
        return f"https://www.acmicpc.net/problem/{m.group(1)}" if m else ""

    @property
    def bugs_dir(self) -> str:
        return self.file("bugs")

    @property
    def example_input(self) -> str:
        """problem.md의 '## 예제' 아래 첫 번째 코드 블록(예제 입력). 없으면 빈 문자열."""
        text = self.summary
        i = text.find("## 예제")
        if i < 0:
            return ""
        j = text.find("```", i)
        if j < 0:
            return ""
        k = text.find("```", j + 3)
        block = text[j + 3:k] if k > 0 else ""
        return block.split("\n", 1)[1] if "\n" in block else ""


def _problem_dirs() -> list[str]:
    if not os.path.isdir(PROBLEMS_DIR):
        return []
    return sorted(
        os.path.join(PROBLEMS_DIR, d)
        for d in os.listdir(PROBLEMS_DIR)
        if os.path.isfile(os.path.join(PROBLEMS_DIR, d, "spec.yaml"))
    )


def load_problem_dir(path: str) -> Problem:
    with open(os.path.join(path, "spec.yaml"), encoding="utf-8") as f:
        spec = yaml.safe_load(f) or {}
    summary = ""
    md = os.path.join(path, "problem.md")
    if os.path.isfile(md):
        with open(md, encoding="utf-8") as f:
            summary = f.read()
    return Problem(
        id=str(spec["id"]),
        title=spec.get("title", ""),
        path=os.path.abspath(path),
        time_limit=float(spec.get("time_limit", 2.0)),
        compare=str(spec.get("compare", "exact")),
        small_max_n=int(spec.get("small_max_n", 8)),
        random_max_n=int(spec.get("random_max_n", 20)),
        tags=list(spec.get("tags", []) or []),
        pitfalls=list(spec.get("pitfalls", []) or []),
        source=str(spec.get("source", "")),
        summary=summary,
        input_format=str(spec.get("input_format", "")).strip(),
        solution_inprocess=bool(spec.get("solution_inprocess", True)),
    )


def load_problem(problem_id: str) -> Problem:
    """'P00' 같은 id 또는 폴더 경로로 문제를 불러온다."""
    if os.path.isdir(problem_id):
        return load_problem_dir(problem_id)
    for d in _problem_dirs():
        name = os.path.basename(d)
        if name == problem_id or name.split("_")[0] == problem_id:
            return load_problem_dir(d)
    raise KeyError(f"문제를 찾을 수 없음: {problem_id}")


def list_problems() -> list[tuple[str, str]]:
    """[(id, 제목), ...]"""
    out = []
    for d in _problem_dirs():
        p = load_problem_dir(d)
        out.append((p.id, p.title))
    return out


# gen.py·validate.py는 우리가 작성한 신뢰할 수 있는 스크립트라서 같은 프로세스 안에서 실행한다.
# (하위 프로세스는 Windows에서 1회 약 0.1초가 걸려 실험이 크게 느려진다.)
# 제출 코드와 정답 코드는 runner.run()으로 항상 별도 프로세스에서 실행한다.
_script_lock = threading.Lock()
_script_cache: dict[str, object] = {}


def run_script(path: str, argv: list[str], stdin_text: str = "") -> tuple[int, str, str]:
    """스크립트를 __main__으로 실행하고 (종료 코드, stdout, stderr)를 돌려준다."""
    code = _script_cache.get(path)
    if code is None:
        with open(path, encoding="utf-8") as f:
            code = compile(f.read(), path, "exec")
        _script_cache[path] = code
    out, err = io.StringIO(), io.StringIO()
    rc = 0
    with _script_lock:
        old = sys.argv, sys.stdin, sys.stdout, sys.stderr
        sys.argv, sys.stdin, sys.stdout, sys.stderr = [path] + argv, io.StringIO(stdin_text), out, err
        try:
            exec(code, {"__name__": "__main__", "__file__": path})
        except SystemExit as e:
            rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        except Exception as e:  # noqa: BLE001 — 스크립트 오류도 결과로 돌려준다
            rc = 1
            err.write(f"{type(e).__name__}: {e}")
        finally:
            sys.argv, sys.stdin, sys.stdout, sys.stderr = old
    return rc, out.getvalue(), err.getvalue()


def gen_input(problem: Problem, seed: int, mode: str = "random", max_n: int | None = None) -> str:
    """문제의 gen.py로 입력 하나를 만든다. 같은 인자면 같은 출력."""
    if max_n is None:
        max_n = problem.small_max_n if mode == "small" else problem.random_max_n
    rc, out, err = run_script(problem.gen, ["--seed", str(seed), "--mode", mode, "--max_n", str(max_n)])
    if rc != 0:
        raise RuntimeError(f"gen.py 실패 ({problem.id}, seed={seed}, mode={mode}): {err.strip()}")
    return out


def validate_input(problem: Problem, input_str: str) -> tuple[bool, str]:
    """(유효 여부, 무효 이유)"""
    rc, _out, err = run_script(problem.validator, [], input_str)
    return rc == 0, err.strip()
