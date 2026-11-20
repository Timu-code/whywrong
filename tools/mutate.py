"""변이 생성기: 정답 코드에 실수를 한 군데씩 넣은 버그 코드(mut_*.py)를 만든다.

사용:
    python tools/mutate.py problems/P01_boj2559_window --max 12
    python tools/mutate.py --all --max 12
    python tools/mutate.py --all --rates-only        # 변이는 그대로 두고 fail_rate만 다시 계산

하는 일
  1. solution.py의 문법 구조(ast)에서 변이할 수 있는 지점을 모두 찾는다 (연산자 목록은 OPERATORS).
  2. 지점마다 원문 텍스트에서 그 부분만 바꿔 변이 코드를 만든다 (형식·줄 번호 유지).
  3. 빠른 입력 60개로 실행해 결과가 같은 중복 변이를 지우고,
     정답과 결과가 같은 변이는 큰 입력 묶음(1,305개)으로 다시 확인해 그래도 같으면 bugs/_unkilled/로 보낸다.
  4. 연산자가 고르게 섞이도록 최대 --max개를 골라 bugs/mut_NNNN.py로 저장하고 labels.csv에 기록한다.
  5. 모든 버그(재현 + 변이)의 fail_rate(무작위 입력 1,000개 중 실패 비율)를 계산해 labels.csv에 채운다.

입력 시드는 실험(시드 0~2 × 실행 번호)과 겹치지 않게 900000번대를 쓴다.
"""
from __future__ import annotations

import argparse
import ast
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from dataclasses import dataclass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.problem import PROBLEMS_DIR, Problem, gen_input, load_problem_dir, run_script  # noqa: E402
from src.runner import PYTHON, PYTHON_FLAGS, same_output  # noqa: E402

HARNESS = os.path.join(ROOT, "tools", "batch_harness.py")
LABEL_FIELDS = ["file", "source", "bug_type", "operator", "line", "note", "fail_rate"]

SMALL_TIMEOUT = 0.5   # 무작위·small 입력 1개당 제한 (정답 코드는 수 밀리초)
MAX_TLE = 30          # TLE가 이만큼 나오면 그 버그의 나머지 입력은 건너뜀

QUICK = [("small", 900000 + i) for i in range(40)] + [("random", 900000 + i) for i in range(20)]
RATE = [("random", 900000 + i) for i in range(1000)]
FULL = RATE + [("small", 950000 + i) for i in range(300)] + [("max", 990000 + i) for i in range(5)]

# 연산자 이름 → 원인 유형
OPERATORS = {
    "cmp_boundary": "BOUND",   # <  ↔ <=,  >  ↔ >=
    "cmp_flip": "LOGIC",       # <  ↔ >,   <= ↔ >=
    "cmp_negate": "LOGIC",     # == ↔ !=
    "range_bound": "BOUND",    # range(a, b) → range(a, b-1) / range(a+1, b) …
    "const_pm1": "BOUND",      # x + c → x + (c±1), x - 1 → x
    "index_pm1": "BOUND",      # a[0] → a[1], a[1:] → a[2:] / a[0:]
    "init_value": "INIT",      # 초기값 0 ↔ 1, 큰 값 → 0
    "minmax_swap": "LOGIC",    # min ↔ max
    "arith_swap": "LOGIC",     # + ↔ - (상수가 아닌 피연산자), += ↔ -=
    "drop_if": "CASE",         # else 없는 if 블록 제거
}

_CMP_BOUNDARY = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt}
_CMP_FLIP = {ast.Lt: ast.Gt, ast.Gt: ast.Lt, ast.LtE: ast.GtE, ast.GtE: ast.LtE}
_CMP_NEGATE = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}
_SYM = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!=",
        ast.Add: "+", ast.Sub: "-"}


@dataclass
class Mutant:
    operator: str
    line: int          # 원본(=변이 파일)에서의 줄 번호
    desc: str          # 사람이 읽을 설명
    source: str        # 변이 코드 전체


# --------------------------------------------------------------------------- 변이 지점 찾기

def _replace_span(src: str, node: ast.AST, new_text: str) -> str:
    """노드가 차지하는 원문 구간을 new_text로 바꾼다 (ast의 열 위치는 UTF-8 바이트 기준)."""
    lines = src.splitlines(keepends=True)
    b = [ln.encode("utf-8") for ln in lines]
    l1, c1, l2, c2 = node.lineno - 1, node.col_offset, node.end_lineno - 1, node.end_col_offset
    head = b[l1][:c1].decode("utf-8")
    tail = b[l2][c2:].decode("utf-8")
    return "".join(lines[:l1]) + head + new_text + tail + "".join(lines[l2 + 1:])


def _seg(src: str, node: ast.AST) -> str:
    return ast.get_source_segment(src, node) or ast.unparse(node)


def _is_int(node, value=None) -> bool:
    ok = isinstance(node, ast.Constant) and type(node.value) is int
    return ok and (value is None or node.value == value)


def _big_value(node) -> bool:
    """float('inf'), -float('inf'), 10**9, -10**9, 큰 정수 상수 같은 '초기 최대/최소값'인지."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        node = node.operand
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "float":
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
        return True
    return _is_int(node) and abs(node.value) >= 10**5


def strip_comments(src: str) -> str:
    """주석을 지운다(줄 수는 유지). 버그 파일에는 주석이 없어야 한다."""
    import io
    import tokenize
    lines = src.split("\n")
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            row, col = tok.start
            lines[row - 1] = lines[row - 1][:col].rstrip()
    return "\n".join(lines)


def find_mutants(src: str) -> list[Mutant]:
    src = strip_comments(src)
    tree = ast.parse(src)
    out: list[Mutant] = []

    def add(op, node, new_text, desc):
        new_src = _replace_span(src, node, new_text)
        if new_src != src:
            out.append(Mutant(op, node.lineno, desc, new_src))

    for node in ast.walk(tree):
        # 비교 연산자
        if isinstance(node, ast.Compare):
            for j, op in enumerate(node.ops):
                for table, name in ((_CMP_BOUNDARY, "cmp_boundary"), (_CMP_FLIP, "cmp_flip"), (_CMP_NEGATE, "cmp_negate")):
                    if type(op) in table:
                        new = ast.Compare(left=node.left, ops=list(node.ops), comparators=node.comparators)
                        new.ops[j] = table[type(op)]()
                        add(name, node, ast.unparse(new),
                            f"{node.lineno}행 비교 `{_SYM[type(op)]}` → `{_SYM[table[type(op)]]}`")
        # range 경계
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "range" and 1 <= len(node.args) <= 3:
            args = node.args
            stop_i = 0 if len(args) == 1 else 1
            stop = _seg(src, args[stop_i])
            for delta in ("- 1", "+ 1"):
                new_args = [_seg(src, a) for a in args]
                new_args[stop_i] = f"{stop} {delta}"
                add("range_bound", node, f"range({', '.join(new_args)})",
                    f"{node.lineno}행 range 끝 `{stop}` → `{stop} {delta}`")
            if len(args) >= 2:
                start = _seg(src, args[0])
                for delta in ("+ 1", "- 1"):
                    new_args = [_seg(src, a) for a in args]
                    new_args[0] = f"{start} {delta}"
                    add("range_bound", node, f"range({', '.join(new_args)})",
                        f"{node.lineno}행 range 시작 `{start}` → `{start} {delta}`")
        # x ± 상수
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)) and _is_int(node.right):
            c, left, sym = node.right.value, _seg(src, node.left), _SYM[type(node.op)]
            cands = [c + 1] + ([c - 1] if c - 1 >= 0 else [])
            for nc in cands:
                add("const_pm1", node, f"{left} {sym} {nc}", f"{node.lineno}행 `{left} {sym} {c}` → `{left} {sym} {nc}`")
            if c == 1:
                add("const_pm1", node, left, f"{node.lineno}행 `{left} {sym} 1` → `{left}`")
        # 상수 ± 피연산자 (1 + n 처럼 상수가 왼쪽)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)) and _is_int(node.left) \
                and not _is_int(node.right):
            c, right, sym = node.left.value, _seg(src, node.right), _SYM[type(node.op)]
            for nc in [c + 1] + ([c - 1] if c - 1 >= 0 else []):
                add("const_pm1", node, f"{nc} {sym} {right}", f"{node.lineno}행 `{c} {sym} {right}` → `{nc} {sym} {right}`")
        # 인덱스·슬라이스 상수 (a[0], a[1:], a[:k])
        if isinstance(node, ast.Subscript):
            sl = node.slice
            if _is_int(sl):
                for nc in [sl.value + 1] + ([sl.value - 1] if sl.value - 1 >= 0 else []):
                    add("index_pm1", sl, str(nc), f"{node.lineno}행 인덱스 `[{sl.value}]` → `[{nc}]`")
            if isinstance(sl, ast.Slice):
                for part in (sl.lower, sl.upper):
                    if _is_int(part):
                        for nc in [part.value + 1] + ([part.value - 1] if part.value - 1 >= 0 else []):
                            add("index_pm1", part, str(nc), f"{node.lineno}행 슬라이스 경계 `{part.value}` → `{nc}`")
        # + ↔ - (상수가 아닌 경우)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)) and not _is_int(node.right):
            other = ast.Sub() if isinstance(node.op, ast.Add) else ast.Add()
            add("arith_swap", node, ast.unparse(ast.BinOp(left=node.left, op=other, right=node.right)),
                f"{node.lineno}행 `{_SYM[type(node.op)]}` → `{_SYM[type(other)]}`")
        if isinstance(node, ast.AugAssign) and isinstance(node.op, (ast.Add, ast.Sub)):
            other = ast.Sub() if isinstance(node.op, ast.Add) else ast.Add()
            add("arith_swap", node, ast.unparse(ast.AugAssign(target=node.target, op=other, value=node.value)),
                f"{node.lineno}행 `{_SYM[type(node.op)]}=` → `{_SYM[type(other)]}=`")
        # 초기값
        if isinstance(node, ast.Assign):
            v = node.value
            if _is_int(v, 0) or _is_int(v, 1):
                add("init_value", v, str(1 - v.value), f"{node.lineno}행 초기값 `{v.value}` → `{1 - v.value}`")
            elif _big_value(v):
                add("init_value", v, "0", f"{node.lineno}행 초기값 `{_seg(src, v)}` → `0`")
        # min ↔ max
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("min", "max"):
            other = "max" if node.func.id == "min" else "min"
            add("minmax_swap", node.func, other, f"{node.lineno}행 `{node.func.id}` → `{other}`")
        # else 없는 if 블록 제거
        if isinstance(node, ast.If) and not node.orelse:
            add("drop_if", node, "pass", f"{node.lineno}~{node.end_lineno}행 if 블록 제거 (`if {_seg(src, node.test)}:`)")

    # 같은 코드가 된 변이 제거
    seen, uniq = set(), []
    for m in out:
        if m.source not in seen:
            seen.add(m.source)
            uniq.append(m)
    return uniq


# --------------------------------------------------------------------------- 묶음 실행

def run_batch(code_path: str, inputs: list[str], timeout: float, max_tle: int | None = None) -> list[tuple[str, str]]:
    """한 프로세스에서 inputs를 차례로 실행. 멈추면(timeout) TLE, 프로세스가 죽으면 RE로 기록하고 다음부터 재시작.
    TLE가 max_tle번 나오면 나머지 입력은 실행하지 않고 'SKIP'으로 둔다 (느린 버그 하나에 수십 분 쓰지 않도록)."""
    tmp = tempfile.mkdtemp(prefix="whywrong_batch_")
    try:
        in_path = os.path.join(tmp, "in.jsonl")
        res_path = os.path.join(tmp, "res.jsonl")
        with open(in_path, "w", encoding="utf-8") as f:
            for s in inputs:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")
        open(res_path, "w").close()
        results: dict[int, tuple[str, str]] = {}
        start = 0
        tle_count = 0
        while start < len(inputs):
            proc = subprocess.Popen([PYTHON, *PYTHON_FLAGS, HARNESS, os.path.abspath(code_path), in_path, str(start), res_path],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=tmp)
            last_size, last_change = -1, time.perf_counter()
            stuck = False
            while proc.poll() is None:
                size = os.path.getsize(res_path)
                if size != last_size:
                    last_size, last_change = size, time.perf_counter()
                elif time.perf_counter() - last_change > timeout:
                    proc.kill()
                    proc.wait()
                    stuck = True
                    break
                time.sleep(0.01)
            with open(res_path, encoding="utf-8") as f:
                for line in f:
                    try:
                        j = json.loads(line)
                    except ValueError:
                        continue
                    results[j["i"]] = (j["s"], j["o"])
            nxt = start
            while nxt in results:
                nxt += 1
            if nxt >= len(inputs):
                break
            results[nxt] = ("TLE" if stuck else "RE", "")
            start = nxt + 1
            if stuck:
                tle_count += 1
                if max_tle is not None and tle_count >= max_tle:
                    for i in range(start, len(inputs)):
                        results[i] = ("SKIP", "")
                    break
        return [results.get(i, ("RE", "")) for i in range(len(inputs))]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class Pool:
    """입력 묶음과 정답 출력 (문제마다 한 번만 만든다)."""

    def __init__(self, p: Problem, spec: list[tuple[str, int]]):
        self.inputs = [gen_input(p, seed, mode) for mode, seed in spec]
        self.expected = []
        for s in self.inputs:
            rc, out, err = run_script(p.solution, [], s)
            if rc != 0:
                raise RuntimeError(f"{p.id} 정답 코드 실패: {err[-200:]}")
            self.expected.append(out)


def outcomes(p: Problem, code_path: str, pool: Pool, timeout: float, max_tle: int | None = None) -> list[str]:
    """입력마다 'OK'(정답과 같음) / 'WA' / 'TLE' / 'RE' / 'SKIP'(실행 안 함)."""
    res = run_batch(code_path, pool.inputs, timeout=timeout, max_tle=max_tle)
    out = []
    for (status, o), exp in zip(res, pool.expected):
        if status != "OK":
            out.append(status)
        else:
            out.append("OK" if same_output(exp, o, p.compare) else "WA")
    return out


# --------------------------------------------------------------------------- labels.csv

def read_labels(p: Problem) -> list[dict]:
    path = os.path.join(p.bugs_dir, "labels.csv")
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_labels(p: Problem, rows: list[dict]) -> None:
    with open(os.path.join(p.bugs_dir, "labels.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LABEL_FIELDS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in LABEL_FIELDS})


def difficulty(rate: float) -> str:
    return "easy" if rate > 0.1 else ("medium" if rate >= 0.01 else "hard")


# --------------------------------------------------------------------------- 메인 처리

def write_fail_rates(p: Problem, rows: list[dict], rate_pool: Pool, log) -> None:
    for r in rows:
        path = os.path.join(p.bugs_dir, r["file"])
        oc = [o for o in outcomes(p, path, rate_pool, SMALL_TIMEOUT, max_tle=MAX_TLE) if o != "SKIP"]
        rate = sum(o != "OK" for o in oc) / len(oc)
        r["fail_rate"] = f"{rate:.4f}"
        note = "" if len(oc) == len(rate_pool.inputs) else f" (TLE {MAX_TLE}회로 {len(oc)}개에서 중단)"
        log(f"    {r['file']:<14} fail_rate={rate:.4f} ({difficulty(rate)}){note}")


def mutate_problem(path: str, max_keep: int, rates_only: bool = False, log=print) -> dict:
    p = load_problem_dir(path)
    t0 = time.perf_counter()
    log(f"[{p.id}] 입력 묶음과 정답 출력 준비")
    rate_pool = Pool(p, RATE)
    rows = read_labels(p)

    if not rates_only:
        # 이전 변이 정리
        for f in os.listdir(p.bugs_dir):
            if f.startswith("mut_") and f.endswith(".py"):
                os.remove(os.path.join(p.bugs_dir, f))
        shutil.rmtree(os.path.join(p.bugs_dir, "_unkilled"), ignore_errors=True)
        rows = [r for r in rows if r.get("source") != "mut"]

        with open(p.solution, encoding="utf-8") as f:
            src = f.read()
        cands = find_mutants(src)
        log(f"[{p.id}] 변이 후보 {len(cands)}개")
        quick, full = Pool(p, QUICK), None
        tmp = tempfile.mkdtemp(prefix="whywrong_mut_")
        kept, unkilled, signatures = [], [], set()
        try:
            for k, m in enumerate(cands):
                mp = os.path.join(tmp, f"m{k}.py")
                with open(mp, "w", encoding="utf-8") as f:
                    f.write(m.source)
                try:
                    compile(m.source, mp, "exec")
                except SyntaxError:
                    continue
                sig = tuple(outcomes(p, mp, quick, SMALL_TIMEOUT, max_tle=MAX_TLE))
                if any(o != "OK" for o in sig):
                    if sig in signatures:          # 빠른 입력에서 결과가 같은 중복 변이
                        continue
                    signatures.add(sig)
                    kept.append((m, False))
                else:                               # 정답과 같아 보임 → 큰 묶음으로 확인
                    full = full or Pool(p, FULL)
                    if any(o not in ("OK", "SKIP") for o in outcomes(p, mp, full, max(2.0, p.time_limit), max_tle=MAX_TLE)):
                        kept.append((m, True))      # 큰 묶음에서만 잡힘 = 어려운 변이
                    else:
                        unkilled.append(m)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

        # 연산자가 고르게 섞이게, 어려운 변이를 먼저 고른다
        by_op = defaultdict(list)
        for m, hard in sorted(kept, key=lambda x: not x[1]):
            by_op[m.operator].append(m)
        chosen = []
        while len(chosen) < max_keep and any(by_op.values()):
            for op in list(OPERATORS):
                if by_op[op] and len(chosen) < max_keep:
                    chosen.append(by_op[op].pop(0))
        chosen.sort(key=lambda m: (m.line, m.operator))

        for i, m in enumerate(chosen, 1):
            name = f"mut_{i:04d}.py"
            # 변이 설명은 labels.csv에만 둔다. 코드 파일에 쓰면 LLM·피험자에게 정답이 노출된다.
            with open(os.path.join(p.bugs_dir, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(m.source)
            rows.append({"file": name, "source": "mut", "bug_type": OPERATORS[m.operator],
                         "operator": m.operator, "line": m.line, "note": m.desc, "fail_rate": ""})
        if unkilled:
            ud = os.path.join(p.bugs_dir, "_unkilled")
            os.makedirs(ud, exist_ok=True)
            for i, m in enumerate(unkilled, 1):
                with open(os.path.join(ud, f"unkilled_{i:04d}.py"), "w", encoding="utf-8") as f:
                    f.write(f"# 정답과 구별되지 않은 변이 ({m.operator}): {m.desc}\n" + m.source)
        log(f"[{p.id}] 잡히는 변이 {len(kept)}개 중 {len(chosen)}개 저장, 동치 의심 {len(unkilled)}개")

    log(f"[{p.id}] fail_rate 계산 (무작위 입력 {len(RATE)}개)")
    write_fail_rates(p, rows, rate_pool, log)
    write_labels(p, rows)
    muts = [r for r in rows if r["source"] == "mut"]
    summary = {
        "problem": p.id,
        "mut": len(muts),
        "unkilled": len(os.listdir(os.path.join(p.bugs_dir, "_unkilled"))) if os.path.isdir(os.path.join(p.bugs_dir, "_unkilled")) else 0,
        "easy": sum(difficulty(float(r["fail_rate"])) == "easy" for r in rows),
        "medium": sum(difficulty(float(r["fail_rate"])) == "medium" for r in rows),
        "hard": sum(difficulty(float(r["fail_rate"])) == "hard" for r in rows),
        "seconds": round(time.perf_counter() - t0, 1),
    }
    log(f"[{p.id}] 완료: {summary}")
    return summary


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--max", type=int, default=12, help="문제당 저장할 변이 수 상한")
    ap.add_argument("--rates-only", action="store_true", help="변이는 그대로 두고 fail_rate만 다시 계산")
    args = ap.parse_args(argv)
    paths = args.paths
    if args.all:
        paths = sorted(os.path.join(PROBLEMS_DIR, d) for d in os.listdir(PROBLEMS_DIR)
                       if os.path.isfile(os.path.join(PROBLEMS_DIR, d, "spec.yaml")))
    if not paths:
        ap.error("문제 폴더를 지정하거나 --all 을 쓰세요")
    summaries = [mutate_problem(pth, args.max, args.rates_only, log=lambda s: print(s, flush=True)) for pth in paths]
    print("\n| 문제 | 변이 | 동치 의심 | 쉬움 | 보통 | 어려움 | 시간(초) |")
    print("|---|---|---|---|---|---|---|")
    for s in summaries:
        print(f"| {s['problem']} | {s['mut']} | {s['unkilled']} | {s['easy']} | {s['medium']} | {s['hard']} | {s['seconds']} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
