"""반례로 실행 따라가기: 반례 입력에서 코드가 줄마다 어떤 변수를 어떻게 바꿨는지 기록한다 (Python만).

사용자가 AI 설명에 기대지 않고 반례를 직접 해석하도록 돕는다(예비 사용 평가에서 반례를 직접 해석한 답이 맞았음).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

TRACER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_trace_values.py")


def trace_values(code_path: str, input_str: str, time_limit: float = 2.0, max_steps: int = 80) -> dict | None:
    """{"steps": [{"line", "code", "changes"}], "total", "cut", "error"} 또는 기록 실패 시 None.

    줄 기록 때문에 느려지므로 시간 제한은 5배(최대 10초). 시간 초과여도 최대 단계까지의 기록은 남는다.
    """
    fd, out = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    try:
        try:
            subprocess.run([sys.executable, "-I", "-S", "-X", "utf8", TRACER, os.path.abspath(code_path), out, str(max_steps)],
                           input=input_str.encode("utf-8"), capture_output=True, timeout=min(time_limit * 5, 10.0),
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        except subprocess.TimeoutExpired:
            pass                                  # 최대 단계에 닿았을 때 이미 써 둔 기록을 쓴다
        try:
            with open(out, encoding="utf-8") as f:
                rec = json.load(f)
        except (OSError, ValueError):
            return None
    finally:
        os.remove(out)
    with open(code_path, encoding="utf-8") as f:
        src = f.read().split("\n")
    for st in rec["steps"]:
        st["code"] = src[st["line"] - 1].rstrip() if 0 < st["line"] <= len(src) else ""   # 들여쓰기는 살린다 (반복문 안인지 보이게)
    return rec


def trace_text(rec: dict | None, max_steps: int = 40) -> str:
    """AI 진단 프롬프트용 짧은 실행 기록: 한 줄 = "단계. line N: 바뀐 변수" (코드는 프롬프트에 줄 번호와 함께 따로 있음).

    작은 모델의 문맥 길이를 넘지 않도록 처음 max_steps 단계만 쓰고, 잘렸으면 그렇다고 적는다.
    """
    if not rec or not rec.get("steps"):
        return "(no trace available)"
    lines = []
    for i, st in enumerate(rec["steps"][:max_steps], 1):
        ch = ", ".join(f"{k}={v}" for k, v in st["changes"].items()) or "-"
        lines.append(f"{i}. line {st['line']}: {ch}")
    shown = min(len(rec["steps"]), max_steps)
    if rec.get("total", shown) > shown:
        lines.append(f"... (first {shown} of {rec['total']} steps shown)")
    if rec.get("error"):
        lines.append(f"an exception was raised at line {rec['error']}")   # _trace_values는 예외가 난 줄 번호를 남긴다
    return "\n".join(lines)
