"""코드 실행과 출력 비교.

run()      : 파이썬 코드 파일을 입력과 함께 실행해 상태(OK/TLE/RE)와 출력을 돌려준다.
same_output(): 두 출력이 같은지 비교한다(끝 공백·끝 빈 줄 무시, 실수 허용 오차 비교 지원).
OutputCache: (문제 id, 입력) → 정답 코드 출력 캐시. 같은 입력으로 정답 코드를 다시 돌리지 않는다.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass

OK, TLE, RE = "OK", "TLE", "RE"

# 실행용 작업 폴더: 제출 코드가 파일을 만들어도 저장소가 더러워지지 않게 한다.
_WORKDIR = tempfile.mkdtemp(prefix="whywrong_run_")

# Windows 가상환경의 python.exe는 기본 인터프리터를 한 번 더 띄우는 런처라 느리다.
# 제출 코드는 표준 라이브러리만 쓰므로 기본 인터프리터를 -I(격리) -S(site 생략)로 직접 실행한다.
PYTHON = getattr(sys, "_base_executable", None) or sys.executable
PYTHON_FLAGS = ["-I", "-S"]


@dataclass
class Result:
    status: str      # OK | TLE | RE
    stdout: str
    stderr: str
    elapsed: float   # 초


def run(code_path: str, input_str: str, time_limit: float = 2.0) -> Result:
    """code_path의 파이썬 코드를 input_str을 표준 입력으로 주고 실행한다."""
    code_path = os.path.abspath(code_path)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    # 입력은 파이프가 아니라 임시 파일로 넘긴다.
    # Windows의 subprocess.run(input=...)은 표준 입력 쓰기가 끝나야 시간 제한을 검사하므로,
    # 큰 입력을 천천히 읽는 코드(TLE 버그)에서는 시간 제한이 사실상 작동하지 않았다(2초 제한에 257초 실행).
    os.makedirs(_WORKDIR, exist_ok=True)   # 임시 폴더가 외부 정리로 지워져도 다시 만든다 (11/20 예비 실험 중 발생)
    fd, in_path = tempfile.mkstemp(dir=_WORKDIR, suffix=".in")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(input_str)
        start = time.perf_counter()
        with open(in_path, "rb") as fin:
            try:
                proc = subprocess.run(
                    [PYTHON, *PYTHON_FLAGS, code_path],
                    stdin=fin,
                    capture_output=True,
                    timeout=time_limit,
                    cwd=_WORKDIR,
                    env=env,
                )
            except subprocess.TimeoutExpired as e:
                return Result(TLE, _decode(e.stdout), _decode(e.stderr), time.perf_counter() - start)
    finally:
        try:
            os.remove(in_path)
        except OSError:
            pass
    elapsed = time.perf_counter() - start
    status = OK if proc.returncode == 0 else RE
    return Result(status, _decode(proc.stdout), _decode(proc.stderr), elapsed)


def _decode(b) -> str:
    if b is None:
        return ""
    if isinstance(b, str):
        return b
    return b.decode("utf-8", "replace").replace("\r\n", "\n")


def normalize(text: str) -> list[str]:
    """줄 끝 공백을 지우고 끝의 빈 줄을 없앤 줄 목록."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return lines


def same_output(expected: str, actual: str, compare: str = "exact") -> bool:
    """compare: 'exact' 또는 'float(1e-6)' 형식."""
    if compare.startswith("float"):
        eps = float(compare[compare.index("(") + 1:compare.index(")")]) if "(" in compare else 1e-6
        a, b = expected.split(), actual.split()
        if len(a) != len(b):
            return False
        for x, y in zip(a, b):
            if x == y:
                continue
            try:
                fx, fy = float(x), float(y)
            except ValueError:
                return False
            if abs(fx - fy) > eps * max(1.0, abs(fx)):
                return False
        return True
    return normalize(expected) == normalize(actual)


def input_key(problem_id: str, input_str: str) -> tuple[str, str]:
    return problem_id, hashlib.sha1(input_str.encode("utf-8")).hexdigest()


class OutputCache:
    """정답 코드 출력 캐시 (메모리)."""

    def __init__(self) -> None:
        self._d: dict[tuple[str, str], Result] = {}
        self.hits = 0
        self.misses = 0

    def get(self, problem_id: str, code_path: str, input_str: str, time_limit: float,
            runner=None) -> Result:
        """runner(code_path, input_str, time_limit) -> Result. 생략하면 run()(별도 프로세스)."""
        key = input_key(problem_id, input_str)
        if key in self._d:
            self.hits += 1
            return self._d[key]
        self.misses += 1
        res = (runner or run)(code_path, input_str, time_limit)
        self._d[key] = res
        return res
