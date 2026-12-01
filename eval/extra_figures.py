"""본 실험 밖의 추가 결과 그래프 (발표·보고서용). 본 실험 그래프(results/main)는 summarize.py가 만든다.

    python eval/extra_figures.py          # results/extra/*.png

- prompt_v3.png: 입력 생성 프롬프트 gen_v2(본 실험 llm) vs gen_v3 재측정. 시드가 여러 개면 평균 ± 표준편차.
- diag_judge.png: 실험 ④ 원인 설명 채점(맞음·부분·틀림), 겉으로 드러나는 오류(TLE·RTE)와 나머지로 나눔.
"""
import csv
import glob
import gzip
import json
import os
import statistics
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "eval"))
from summarize import FONTS, SURFACE, TEXT, TEXT_SOFT, finish, style_axes  # noqa: E402

OUT = os.path.join(ROOT, "results", "extra")
V2 = ("#9ec5f4", "#3f7fcc")
V3 = ("#f8b596", "#d9673a")
JUDGE = {"맞음": ("#93d9bf", "#2f9e74"), "부분": ("#f5d27e", "#b98a1c"), "틀림": ("#f1a6c4", "#cf5f8c")}


def _rows(pattern):
    for path in sorted(glob.glob(os.path.join(ROOT, pattern))):
        opener = gzip.open if path.endswith(".gz") else open
        with opener(path, "rt", encoding="utf-8") as f:
            for line in f:
                yield json.loads(line)


def _per_seed(rows):
    """시드별 (전체 무효율, P10 무효율, 발견율). 같은 (문제, 버그, 시드)는 한 번만 센다."""
    seen, by = set(), {}
    for r in rows:
        key = (r["problem"], r["bug"], r["seed"])
        if key in seen or r.get("error"):
            continue
        seen.add(key)
        s = by.setdefault(r["seed"], {"inv": 0, "all": 0, "p10inv": 0, "p10all": 0, "found": 0, "n": 0})
        s["inv"] += r["invalid"]
        s["all"] += r["invalid"] + r["execs"]
        if r["problem"] == "P10":
            s["p10inv"] += r["invalid"]
            s["p10all"] += r["invalid"] + r["execs"]
        s["found"] += r["found"]
        s["n"] += 1
    return {k: (v["inv"] / v["all"], v["p10inv"] / v["p10all"], v["found"] / v["n"]) for k, v in by.items()}


def _mean_sd(values):
    return statistics.mean(values), (statistics.stdev(values) if len(values) > 1 else 0.0)


def prompt_chart():
    v2 = _per_seed(r for r in _rows("results/raw/exp_main.jsonl.gz") if r["method"] == "llm")
    v3 = _per_seed(_rows("results/raw/prompt_v3*.jsonl*"))   # 시드 0(prompt_v3) + 시드 1·2(prompt_v3_s12)
    groups = ["무효 입력\n(전체)", "무효 입력\n(P10 체스판, 보드 8×8 이상)", "반례 발견율"]
    fig, ax = plt.subplots(figsize=(9.5, 5.4))
    style_axes(ax)
    w = 0.34
    for j, (name, data, color) in enumerate((("gen_v2 (본 실험)", v2, V2), ("gen_v3 (개선)", v3, V3))):
        stats = [_mean_sd([s[i] for s in data.values()]) for i in range(3)]
        xs = [i + (j - 0.5) * w for i in range(3)]
        bars = ax.bar(xs, [m for m, _ in stats], width=w, color=color[0], edgecolor=color[1], linewidth=1.4,
                      yerr=[sd for _, sd in stats] if len(data) > 1 else None, capsize=5, ecolor=TEXT_SOFT,
                      label=f"{name}, 시드 {len(data)}개")
        for bar, (m, sd) in zip(bars, stats):
            ax.text(bar.get_x() + bar.get_width() / 2, m + sd + 0.02, f"{m:.0%}", ha="center", va="bottom",
                    fontsize=11, fontweight="bold", color=TEXT)
    ax.set_xticks(range(3))
    ax.set_xticklabels(groups, fontsize=11, color=TEXT)
    ax.legend(frameon=False, fontsize=10.5, loc="upper right")
    n2, n3 = len(v2), len(v3)
    note = ("시드가 여러 개인 쪽은 평균 ± 표준편차. " if max(n2, n3) > 1 else "") + "같은 버그 132개, llm 방법, qwen2.5-coder:3b, 예산 200개 또는 60초"
    finish(fig, os.path.join(OUT, "prompt_v3.png"), "입력 생성 프롬프트 개선: 규칙 위반이 줄었다",
           "\"작게 써라(n ≤ 6)\" 한 줄을 \"제약이 허용하는 가장 작은 크기\"로 바꿈\n" + note)


def judge_chart():
    path = os.path.join(ROOT, "results", "diag_review_qwen2.5-coder_3b.csv")
    with open(path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    col = next(c for c in rows[0] if c.startswith("judge"))
    groups = [("시간 초과·실행 오류", [r for r in rows if r["label_type"] in ("TLE", "RTE")]),
              ("그 밖의 유형", [r for r in rows if r["label_type"] not in ("TLE", "RTE")]),
              ("전체", rows)]
    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#ecebe7")
    ax.tick_params(colors=TEXT_SOFT, length=0, labelsize=11)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    for i, (name, rs) in enumerate(reversed(groups)):
        left = 0.0
        for k in ("맞음", "부분", "틀림"):
            n = sum(r[col].strip() == k for r in rs)
            share = n / len(rs)
            ax.barh(i, share, left=left, height=0.55, color=JUDGE[k][0], edgecolor=JUDGE[k][1], linewidth=1.3,
                    label=k if i == 0 else None)
            if n:   # 좁은 칸에는 숫자만
                ax.text(left + share / 2, i, f"{k} {n}" if share >= 0.1 else str(n), ha="center", va="center",
                        fontsize=10.5, color=TEXT, fontweight="bold")
            left += share
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels([f"{n} ({len(rs)}개)" for n, rs in reversed(groups)], fontsize=11, color=TEXT)
    ax.set_xlim(0, 1)
    ax.legend(frameon=False, fontsize=10.5, ncol=3, loc="lower right", bbox_to_anchor=(1, 1.0))
    finish(fig, os.path.join(OUT, "diag_judge.png"), "AI 원인 설명은 겉으로 드러나는 오류에서만 맞았다",
           "실험 ④: 재현 버그 30개의 AI 설명을 정답 원인과 비교해 채점 (qwen2.5-coder:3b)\n"
           "그 밖의 유형: 논리·경계·특수 경우·출력 형식·초기값")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    plt.rcParams["font.family"] = FONTS
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.facecolor"] = SURFACE
    prompt_chart()
    judge_chart()
    print("saved", OUT)
