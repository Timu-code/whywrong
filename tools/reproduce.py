"""한 줄 재현: 저장소의 원자료(results/raw)로 결과 표·그래프·검산·그림을 모두 다시 만들고, 저장소와 같은지 확인한다.

    python tools/reproduce.py            # 몇 분, AI(Ollama) 필요 없음
    python tools/reproduce.py --full     # + 느린 테스트 포함 전체 테스트, 문제 패키지 점검

실험 자체(AI 호출)를 다시 돌리는 것은 아니다. 실험은 eval/run_eval.py로 돌리고(README "사용법"), 이 스크립트는 그 결과에서
보고서·발표의 숫자와 그림이 그대로 나오는지 확인한다. 마지막에 git으로 바뀐 파일이 없으면 재현된 것이다.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
RAW = "results/raw/"

STEPS = [
    ("본 실험 결과 표·그래프 (results/main)",
     [PY, "eval/summarize.py", RAW + "exp_main.jsonl.gz", RAW + "exp_model_1_5b.jsonl.gz", RAW + "exp_model_7b.jsonl.gz",
      "--out", "results/main"]),
    ("교차 검산 (pandas 없이 다시 계산, results/main/crosscheck.md와 비교)", [PY, "eval/crosscheck.py"]),
    ("실험 ④ 원인 진단 요약", [PY, "eval/diag_eval.py", "--summary", RAW + "diag_qwen2.5-coder_3b.jsonl.gz"]),
    ("원인 진단에 실행 기록 넣기 요약 (diag_v4, 미채택)",
     [PY, "eval/diag_eval.py", "--summary", RAW + "diag_qwen2.5-coder_3b_diag_v4.jsonl.gz"]),
    ("추가 그래프 (results/extra)", [PY, "eval/extra_figures.py"]),
    ("구조 그림 (docs/figures)", [PY, "docs/make_figures.py"]),
]
FULL = [
    ("문제 패키지 점검", [PY, "tools/check_problem.py", "--all"]),
    ("전체 테스트 (느린 테스트 포함)", [PY, "-m", "pytest", "-q", "-m", "slow or not slow"]),
]


def run(name, cmd) -> bool:
    t0 = time.perf_counter()
    print(f"\n== {name}", flush=True)
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
    out = (proc.stdout + proc.stderr).strip().splitlines()
    for line in out[-12:]:                     # 끝부분만 (전체는 각 스크립트를 직접 돌려 보면 된다)
        print("   " + line)
    ok = proc.returncode == 0
    print(f"   → {'성공' if ok else '실패'} ({time.perf_counter() - t0:.0f}초)", flush=True)
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--full", action="store_true", help="전체 테스트와 문제 패키지 점검까지")
    args = ap.parse_args()
    steps = STEPS + (FULL if args.full else [])
    results = [(name, run(name, cmd)) for name, cmd in steps]

    print("\n== 저장소와 비교 (다시 만든 파일이 커밋된 것과 같은지)")
    diff = subprocess.run(["git", "status", "--short", "--", "results", "docs/figures"], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    changed = [l for l in diff.stdout.splitlines() if l.strip()]
    if diff.returncode != 0:
        print("   git을 쓸 수 없어 비교하지 못했다 (저장소 폴더에서 실행했는지 확인)")
    elif changed:
        print("   바뀐 파일이 있다 (그림은 글꼴·라이브러리 버전에 따라 픽셀이 달라질 수 있음):")
        for line in changed:
            print("   " + line)
    else:
        print("   바뀐 파일 없음 — 결과가 그대로 재현됐다")

    failed = [n for n, ok in results if not ok]
    print("\n" + ("모든 단계 성공" if not failed else "실패한 단계: " + ", ".join(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
