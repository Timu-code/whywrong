"""반례 입력으로 코드를 실행하며 줄마다 바뀐 변수 값을 기록한다 (src/stepper.py가 하위 프로세스로 부름).

    python -I -S _trace_values.py <코드 경로> <기록 파일> <최대 단계 수>

표준 입출력은 그대로 코드에 넘긴다. 기록은 JSON: {"steps": [{"line": 줄, "changes": {이름: 값}}, ...], "total": 단계 수, "error": 줄}
한 단계 = 한 줄을 실행한 뒤 바뀐 변수. 최대 단계에 닿으면 그때까지를 바로 써 두고 기록을 멈춘다
(그래야 그 뒤에 시간 초과로 죽어도 기록이 남는다).
"""
import json
import os
import sys
import types

target, out_path, max_steps = os.path.abspath(sys.argv[1]), sys.argv[2], int(sys.argv[3])
steps, state = [], {"total": 0, "done": False, "error": None}
prev = {}          # 프레임별 (직전 줄, 직전 변수 값)


def _show(v):
    if isinstance(v, (types.ModuleType, types.FunctionType, type, types.BuiltinFunctionType)):
        return None                                   # 모듈·함수·클래스는 값이 아니라 뺀다
    try:
        text = repr(v)
    except Exception:  # noqa: BLE001
        return None
    return text if len(text) <= 60 else text[:57] + "..."


def _snapshot(frame):
    out = {}
    for k, v in frame.f_locals.items():
        if k.startswith("__") or k in ("input", "sys"):
            continue
        s = _show(v)
        if s is not None:
            out[k] = s
    return out


def _write():
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"steps": steps, "total": state["total"], "error": state["error"], "cut": state["done"]}, f,
                  ensure_ascii=False)


def _record(frame, line_after):
    """frame의 직전 줄을 실행한 결과(바뀐 변수)를 한 단계로 남긴다."""
    key = id(frame)
    last_line, last_vars = prev.get(key, (None, {}))
    now = _snapshot(frame)
    if last_line is not None:
        changes = {k: v for k, v in now.items() if last_vars.get(k) != v}
        state["total"] += 1
        if not state["done"]:
            steps.append({"line": last_line, "changes": changes})
            if len(steps) >= max_steps:
                state["done"] = True
                _write()
    prev[key] = (line_after, now)


def _local(frame, event, arg):
    if event == "line":
        _record(frame, frame.f_lineno)
    elif event == "return":
        _record(frame, None)
        prev.pop(id(frame), None)
    elif event == "exception":
        state["error"] = frame.f_lineno
    return _local


def _global(frame, event, arg):
    return _local if frame.f_code.co_filename == target else None


with open(target, encoding="utf-8") as f:
    code = compile(f.read(), target, "exec")
sys.argv = [target]
sys.settrace(_global)
try:
    exec(code, {"__name__": "__main__", "__file__": target})
finally:
    sys.settrace(None)
    if not state["done"]:
        _write()
