"""제출 코드를 실행하면서 실행된 줄 번호를 기록한다 (src/localize.py가 하위 프로세스로 부름).

    python -I -S _trace.py <코드 경로> <줄 기록 파일>

표준 입출력은 그대로 코드에 넘기고, 실행된 줄 번호는 따로 파일에 쓴다 (출력 비교를 방해하지 않게).
"""
import os
import sys

target, out_path = os.path.abspath(sys.argv[1]), sys.argv[2]
lines = set()


def _local(frame, event, arg):
    if event == "line":
        lines.add(frame.f_lineno)
    return _local


def _global(frame, event, arg):
    return _local if frame.f_code.co_filename == target else None   # 코드 파일 안의 줄만


def _write():
    with open(out_path, "w") as f:
        f.write(" ".join(map(str, sorted(lines))))


with open(target, encoding="utf-8") as f:
    code = compile(f.read(), target, "exec")
sys.argv = [target]
sys.settrace(_global)
try:
    exec(code, {"__name__": "__main__", "__file__": target})
finally:
    sys.settrace(None)
    _write()
