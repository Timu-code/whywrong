"""실험 배치 실행: 설정 파일의 (문제 × 버그 × 방법 × 모델 × 시드) 조합을 모두 돌려 jsonl로 남긴다.

사용:
    python eval/run_eval.py --config configs/smoke.yaml
    python eval/run_eval.py --config configs/exp_main_B.yaml --out results/raw/main_B.jsonl

- 한 조합 = 결과 한 줄 (docs/interfaces.md의 결과 jsonl 형식).
- 중간에 꺼져도 같은 명령을 다시 실행하면 이미 끝난 조합은 건너뛰고 이어서 돈다.
- 한 조합이 실패해도(예외) 기록하고 다음으로 넘어간다. 단, Ollama 서버 연결이 끊기면 결과가 오염되지 않게 멈춘다.

설정 파일 예 (configs/smoke.yaml):
    name: smoke
    problems: [P01, P02]          # 또는 all
    bug_sources: [repro, mut]     # 사용할 버그 종류
    bugs_per_problem: 5           # 문제당 최대 버그 수 (생략하면 전부)
    difficulty: [easy, medium, hard]   # 생략하면 전부
    methods: [random, edge, llm, hybrid]
    models: [qwen2.5-coder:3b]    # llm·hybrid에만 적용
    seeds: [0]
    budget: 200
    time_budget: 60
    max_rounds: 3
    prompt: gen_v2                # LLM 프롬프트 버전 (prompts/<이름>.txt)
    sample: 15                    # (선택) 고른 버그 중 무작위로 N개만
    sample_seed: 0
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import platform
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import yaml  # noqa: E402

from src.llm import LLMUnavailable  # noqa: E402
from src.pipeline import LLM_METHODS, find_counterexample  # noqa: E402
from src.problem import _problem_dirs, load_problem_dir  # noqa: E402

DROP_KEYS = ("expected", "actual")   # 출력 원문은 크기만 커서 저장하지 않음 (반례 입력은 남김)


def difficulty(rate: str) -> str:
    if rate in ("", None):
        return ""
    r = float(rate)
    return "easy" if r > 0.1 else ("medium" if r >= 0.01 else "hard")


def git_tag() -> str:
    try:
        out = subprocess.run(["git", "describe", "--tags", "--always", "--dirty"], cwd=ROOT,
                             capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def select_bugs(cfg: dict) -> list[tuple]:
    """[(problem, bug_file, label_row), ...]"""
    want = cfg.get("problems", "all")
    sources = set(cfg.get("bug_sources", ["repro", "mut"]))
    diffs = set(cfg.get("difficulty", ["easy", "medium", "hard"]))
    per = cfg.get("bugs_per_problem")
    out = []
    for d in _problem_dirs():
        p = load_problem_dir(d)
        if p.id == "P00" or (want != "all" and p.id not in want):
            continue
        with open(os.path.join(p.bugs_dir, "labels.csv"), encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f)
                    if r["source"] in sources and difficulty(r.get("fail_rate", "")) in diffs | {""}]
        if per:
            # 재현 버그를 먼저, 그다음 변이 (파일 이름 순서로 결정적)
            rows.sort(key=lambda r: (r["source"] != "repro", r["file"]))
            rows = rows[:per]
        out += [(p, r["file"], r) for r in rows]
    if cfg.get("sample"):
        import random as _random
        rng = _random.Random(cfg.get("sample_seed", 0))
        out = sorted(rng.sample(out, min(cfg["sample"], len(out))), key=lambda x: (x[0].id, x[1]))
    return out


def combos(cfg: dict):
    for p, bug, row in select_bugs(cfg):
        for method in cfg["methods"]:
            models = cfg.get("models", [None]) if method in LLM_METHODS else [None]
            for model in models:
                for seed in cfg.get("seeds", [0]):
                    yield p, bug, row, method, model, seed


def key_of(problem_id, bug, method, model, seed) -> str:
    return f"{problem_id}|{bug}|{method}|{model or '-'}|{seed}"


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", help="결과 jsonl (기본: results/raw/<name>.jsonl)")
    args = ap.parse_args(argv)
    with open(args.config, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    out = args.out or os.path.join(ROOT, "results", "raw", f"{cfg['name']}.jsonl")
    os.makedirs(os.path.dirname(out), exist_ok=True)

    done = set()
    if os.path.isfile(out):
        keep, retry = [], 0
        with open(out, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if r.get("error"):          # 실행 오류였던 조합은 지우고 다시 돈다
                    retry += 1
                    continue
                keep.append(line.rstrip("\n") + "\n")
                done.add(key_of(r["problem"], r["bug"], r["method"], r.get("model"), r["seed"]))
        if retry:
            with open(out, "w", encoding="utf-8") as f:
                f.writelines(keep)
            print(f"실행 오류였던 조합 {retry}개를 다시 실행합니다.", flush=True)

    todo = [c for c in combos(cfg) if key_of(c[0].id, c[1], c[3], c[4], c[5]) not in done]
    total = len(todo) + len(done)
    tag, pc = git_tag(), platform.node()
    print(f"[{cfg['name']}] 전체 {total}개, 완료 {len(done)}개, 남은 {len(todo)}개 → {out}  (코드 {tag}, PC {pc})", flush=True)

    t0 = time.perf_counter()
    for k, (p, bug, row, method, model, seed) in enumerate(todo, 1):
        try:
            rec = find_counterexample(p, os.path.join(p.bugs_dir, bug), method=method,
                                      budget=cfg.get("budget", 200), seed=seed, model=model,
                                      time_budget=cfg.get("time_budget", 60), max_rounds=cfg.get("max_rounds", 3),
                                      prompt=cfg.get("prompt", "gen_v2"))
            error = ""
        except LLMUnavailable as e:
            print(f"\n중단: {e}\n같은 명령을 다시 실행하면 여기서부터 이어서 돕니다.", flush=True)
            return 2
        except Exception as e:  # noqa: BLE001 — 한 조합의 실패가 전체를 멈추지 않게
            rec = {"problem": p.id, "bug": bug, "method": method, "model": model, "seed": seed, "found": None}
            error = f"{type(e).__name__}: {e}"[:500]
        for kk in DROP_KEYS:
            rec.pop(kk, None)
        rec.update(model=model, bug_source=row["source"], bug_type=row["bug_type"], operator=row.get("operator", ""),
                   fail_rate=row.get("fail_rate", ""), difficulty=difficulty(row.get("fail_rate", "")),
                   git_tag=tag, pc=pc, config=cfg["name"], error=error,
                   time=dt.datetime.now().isoformat(timespec="seconds"))
        with open(out, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        el = time.perf_counter() - t0
        eta = el / k * (len(todo) - k)
        mark = "찾음" if rec.get("found") else ("오류" if error else "못 찾음")
        print(f"  {len(done) + k}/{total}  {p.id} {bug:<12} {method:<6} {(model or '-'):<20} s{seed}  {mark:<4}"
              f"  {rec.get('elapsed', 0):>6.1f}s   남은 시간 약 {eta / 60:.0f}분", flush=True)
    print(f"[{cfg['name']}] 완료 ({(time.perf_counter() - t0) / 60:.1f}분)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
