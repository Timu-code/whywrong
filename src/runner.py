"""코드 실행과 출력 비교.

run()      : 코드 파일(Python, 웹에서는 C/C++/Java/JS/TS도)을 입력과 함께 실행해 상태(OK/TLE/RE)와 출력을 돌려준다.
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
import traceback
from dataclasses import dataclass

OK, TLE, RE = "OK", "TLE", "RE"

# 실행용 작업 폴더: 제출 코드가 파일을 만들어도 저장소가 더러워지지 않게 한다.
_WORKDIR = tempfile.mkdtemp(prefix="whywrong_run_")

# Windows 가상환경의 python.exe는 기본 인터프리터를 한 번 더 띄우는 런처라 느리다.
# 제출 코드는 표준 라이브러리만 쓰므로 기본 인터프리터를 -I(격리) -S(site 생략)로 직접 실행한다.
PYTHON = getattr(sys, "_base_executable", None) or sys.executable
PYTHON_FLAGS = ["-I", "-S", "-X", "utf8"]   # -I는 PYTHONIOENCODING을 무시하므로 UTF-8 모드를 직접 켠다 (한글 출력이 cp949로 깨지지 않게)

# 제출 코드 언어 (웹 확장 기능. 실험은 Python만 쓴다). 확장자로 언어를 정한다.
# slack: 시간 제한에 더해 주는 시작 시간(초). JVM·Node는 프로그램 시작만 수백 ms가 걸린다.
LANGS = {
    "python": {"note": "", "ext": ".py", "fence": "python", "name": "Python", "slack": 0.0},
    "c": {"note": "gcc, C11로 컴파일합니다.", "ext": ".c", "fence": "c", "name": "C", "slack": 0.0},
    "cpp": {"note": "g++, C++17로 컴파일합니다.", "ext": ".cpp", "fence": "cpp", "name": "C++", "slack": 0.0},
    "java": {"note": "클래스 이름을 Main으로 써 주세요.","ext": ".java", "fence": "java", "name": "Java", "slack": 1.0},
    "js": {"note": "Node.js로 실행합니다. 입력은 require(\"fs\").readFileSync(0)로 읽으세요.", "ext": ".js", "fence": "javascript", "name": "JavaScript", "slack": 0.3},
    "ts": {"note": "Node.js로 바로 실행합니다 (타입은 검사하지 않음).", "ext": ".ts", "fence": "typescript", "name": "TypeScript", "slack": 0.5},
}
_EXT_LANG = {v["ext"]: k for k, v in LANGS.items()}
_COMPILE_TIMEOUT = 60.0


class CompileError(RuntimeError):
    """제출 코드를 컴파일하지 못함. 메시지를 그대로 화면에 보여 준다."""


def lang_of(code_path: str) -> str:
    return _EXT_LANG.get(os.path.splitext(code_path)[1].lower(), "python")


def _node_strips_types() -> bool:
    """Node 22.6 이상은 --experimental-strip-types로 .ts를 바로 실행한다 (tsc 불필요)."""
    try:
        v = subprocess.run(["node", "--version"], capture_output=True, text=True, timeout=10).stdout.strip()
        major, minor = (int(x) for x in v.lstrip("v").split(".")[:2])
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    return (major, minor) >= (22, 6)


def available_langs() -> list[str]:
    """이 PC에서 쓸 수 있는 언어. 컴파일러·런타임이 없는 언어는 빠진다 (Python은 항상)."""
    import shutil
    have = {"python": True, "c": bool(shutil.which("gcc")), "cpp": bool(shutil.which("g++")),
            "java": bool(shutil.which("javac") and shutil.which("java")), "js": bool(shutil.which("node"))}
    have["ts"] = have["js"] and _node_strips_types()
    return [k for k in LANGS if have[k]]


_prepared: dict[tuple[str, float], list[str]] = {}   # (원본 경로, 수정 시각) → 실행 명령


def prepare(code_path: str) -> list[str]:
    """실행 명령을 돌려준다. 컴파일 언어는 처음 한 번만 컴파일한다 (실패하면 CompileError)."""
    code_path = os.path.abspath(code_path)
    key = (code_path, os.path.getmtime(code_path))
    if key in _prepared:
        return _prepared[key]
    lang = lang_of(code_path)
    if lang == "python":
        # 문법 오류는 어떤 입력에서도 실행되지 않으므로 반례가 아니라 컴파일 언어처럼 바로 알린다 (실행하지 않고 문법만 검사)
        with open(code_path, encoding="utf-8", errors="replace") as f:
            src = f.read()
        try:
            compile(src, "제출 코드", "exec")
        except (SyntaxError, ValueError) as e:
            raise CompileError("문법 오류:\n" + "".join(traceback.format_exception_only(type(e), e)).strip()) from None
        cmd = [PYTHON, *PYTHON_FLAGS, code_path]
    elif lang in ("js", "ts"):
        cmd = ["node", "--no-warnings", *(["--experimental-strip-types"] if lang == "ts" else []), code_path]
    else:
        os.makedirs(_WORKDIR, exist_ok=True)
        out = tempfile.mkdtemp(dir=_WORKDIR, prefix="build_")
        if lang == "java":
            with open(code_path, encoding="utf-8") as f:
                src = f.read()
            if "class Main" not in src:
                raise CompileError("Java는 public class Main 안에 작성해 주세요.")
            main = os.path.join(out, "Main.java")      # public class Main은 파일 이름이 Main.java여야 한다
            with open(main, "w", encoding="utf-8") as f:
                f.write(src)
            build = ["javac", "-encoding", "UTF-8", "-d", out, main]
            cmd = ["java", "-Xss256m", "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-cp", out, "Main"]
        else:
            exe = os.path.join(out, "main.exe")
            # -static: Windows에서 MinGW DLL을 PATH에 두지 않아도 실행되게 한다 (macOS는 정적 링크를 지원하지 않아 Windows만)
            build = (["gcc", "-std=c11"] if lang == "c" else ["g++", "-std=c++17"]) + \
                ["-O2", *(["-static"] if os.name == "nt" else []), "-o", exe, code_path] + (["-lm"] if lang == "c" else [])
            cmd = [exe]
        try:
            p = subprocess.run(build, capture_output=True, timeout=_COMPILE_TIMEOUT, cwd=out)
        except subprocess.TimeoutExpired:
            raise CompileError(f"컴파일이 {_COMPILE_TIMEOUT:.0f}초 안에 끝나지 않았습니다.") from None
        if p.returncode != 0:
            msg = (_decode(p.stderr) or _decode(p.stdout)).replace(out + os.sep, "").replace(code_path, "제출 코드")
            raise CompileError("컴파일 오류:\n" + msg[-2000:])
    _prepared[key] = cmd
    return cmd


@dataclass
class Result:
    status: str      # OK | TLE | RE
    stdout: str
    stderr: str
    elapsed: float   # 초


def run(code_path: str, input_str: str, time_limit: float = 2.0) -> Result:
    """code_path의 코드를 input_str을 표준 입력으로 주고 실행한다. 언어는 확장자로 정한다."""
    code_path = os.path.abspath(code_path)
    cmd = prepare(code_path)
    time_limit += LANGS[lang_of(code_path)]["slack"]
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
                    cmd,
                    stdin=fin,
                    capture_output=True,
                    timeout=time_limit,
                    cwd=_WORKDIR,
                    env=env,
                )
            except subprocess.TimeoutExpired as e:
                return Result(TLE, _decode(e.stdout), _hide_path(_decode(e.stderr), code_path), time.perf_counter() - start)
    finally:
        try:
            os.remove(in_path)
        except OSError:
            pass
    elapsed = time.perf_counter() - start
    status = OK if proc.returncode == 0 else RE
    return Result(status, _decode(proc.stdout), _hide_path(_decode(proc.stderr), code_path), elapsed)


def _hide_path(text: str, code_path: str) -> str:
    """오류 메시지의 코드 파일 경로(웹 제출은 사용자 이름이 든 임시 폴더)를 "제출 코드"로 바꾼다. 컴파일 오류와 같은 표기."""
    return text.replace(code_path, "제출 코드") if text else text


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
