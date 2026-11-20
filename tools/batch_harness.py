"""한 프로세스에서 여러 입력으로 코드를 실행하는 하네스 (tools/mutate.py 전용).

사용: python batch_harness.py <code.py> <inputs.jsonl> <start_index> <results.jsonl>
inputs.jsonl 한 줄 = JSON 문자열(입력 원문). start_index부터 차례로 실행하고,
입력마다 결과 한 줄 {"i": 번호, "s": "OK"|"RE", "o": 출력}을 results.jsonl에 추가한다.
무한 루프·프로세스 비정상 종료는 부모(tools/mutate.py)가 감시해서 TLE/RE로 처리하고 다음 입력부터 다시 띄운다.
"""
import io
import json
import sys


def main():
    code_path, inputs_path, start, results_path = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    with open(code_path, encoding="utf-8") as f:
        code = compile(f.read(), code_path, "exec")
    with open(inputs_path, encoding="utf-8") as f:
        inputs = [json.loads(line) for line in f]
    real_stdin, real_stdout, real_stderr = sys.stdin, sys.stdout, sys.stderr
    with open(results_path, "a", encoding="utf-8") as res:
        for i in range(start, len(inputs)):
            out = io.StringIO()
            status = "OK"
            sys.stdin, sys.stdout, sys.stderr = io.StringIO(inputs[i]), out, io.StringIO()
            try:
                exec(code, {"__name__": "__main__", "__file__": code_path})
            except SystemExit as e:
                if e.code not in (None, 0):
                    status = "RE"
            except BaseException:  # noqa: BLE001 — 제출 코드의 모든 예외는 RE
                status = "RE"
            finally:
                sys.stdin, sys.stdout, sys.stderr = real_stdin, real_stdout, real_stderr
            res.write(json.dumps({"i": i, "s": status, "o": out.getvalue()}, ensure_ascii=False) + "\n")
            res.flush()


if __name__ == "__main__":
    main()
