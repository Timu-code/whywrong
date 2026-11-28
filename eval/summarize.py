import argparse
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def write_model_summary(results, out):
    ai_methods = ["llm", "llm_random", "hybrid"]
    ai_results = results.loc[
        results["method"].isin(ai_methods)
        & results["model"].ne("-")
        & results["model"].ne("")
    ]

    # 방법도 기준에 넣는다: 3B에만 있는 방법(llm_random)이 섞이지 않게
    case_keys = ["method", "problem", "bug", "seed"]
    model_count = ai_results["model"].nunique()
    models_per_case = ai_results.groupby(case_keys)["model"].transform("nunique")
    common_results = ai_results.loc[models_per_case.eq(model_count)]

    group_keys = ["method", "model"]
    model_table = common_results.groupby(group_keys).agg(
        kill_rate=("found", "mean"),
        invalid=("invalid", "sum"),
        llm_candidates=("llm_candidates", "sum"),
        parse_fail=("parse_fail", "sum"),
        llm_calls=("llm_calls", "sum"),
    )

    candidates = model_table["llm_candidates"]
    calls = model_table["llm_calls"]
    model_table["invalid_rate"] = model_table["invalid"] / candidates.where(
        candidates.ne(0)
    )
    model_table["parse_fail_rate"] = model_table["parse_fail"] / calls.where(
        calls.ne(0)
    )

    times_by_bug = common_results.groupby(
        group_keys + ["problem", "bug"]
    )["llm_time"].mean()
    model_table["mean_llm_time_per_bug"] = times_by_bug.groupby(
        level=group_keys
    ).mean()

    columns = [
        "kill_rate",
        "invalid_rate",
        "parse_fail_rate",
        "mean_llm_time_per_bug",
    ]
    model_summary = model_table[columns]
    model_summary.attrs["size"] = experiment_size(common_results) if len(common_results) else (0, 0)
    model_summary.to_csv(out / "rq3_model_size.csv")
    return model_summary


def experiment_size(results):
    seed_count = results["seed"].nunique()
    bug_count = results[["problem", "bug"]].drop_duplicates().shape[0]
    return seed_count, bug_count


def method_model_label(method, model):
    """표 열·그래프 범례용 이름: 'hybrid (3b)', AI를 안 쓰는 방법은 'edge'."""
    return method if model == "-" else f"{method} ({str(model).split(':')[-1]})"


def method_model_labels(index):
    return [
        method if model == "-" else f"{method}\n{model}"
        for method, model in index
    ]


# ---------------------------------------------------------------- 그래프
# 방법 순서와 색은 모든 그래프에서 같다 (색은 방법을 따라가고, 순위를 따라가지 않는다).
# 앞 3개는 전문가 생성기 없음, 뒤 2개는 전문가 생성기 있음 (실험의 비교 구도).
# 색은 파스텔 채우기 + 같은 색 계열의 진한 테두리. 파스텔은 흰 배경 대비가 낮아서
# 테두리로 막대 모양을 잡고, 모든 막대에 값을 적고, 방법 이름을 축이나 범례에 항상 적는다.
METHOD_ORDER = ["random", "llm", "llm_random", "edge", "hybrid"]
METHOD_COLOR = {
    "random": "#9ec5f4",
    "llm": "#f8b596",
    "llm_random": "#93d9bf",
    "edge": "#f5d27e",
    "hybrid": "#f1a6c4",
}
METHOD_EDGE = {
    "random": "#3f7fcc",
    "llm": "#d9673a",
    "llm_random": "#2f9e74",
    "edge": "#b98a1c",
    "hybrid": "#cf5f8c",
}
NO_EXPERT = {"random", "llm", "llm_random"}
METHOD_DESC = {
    "random": "무작위",
    "llm": "AI만",
    "llm_random": "AI + 무작위",
    "edge": "경계값",
    "hybrid": "AI + 경계값\n+ 무작위",
}


def method_tick(m):
    """가로축 이름: 코드 이름 + 한국어 설명 두 줄."""
    return f"{m}\n{METHOD_DESC.get(m, '')}"


def method_legend(m):
    """범례 이름: 'llm_random (AI + 무작위)'."""
    return f"{m} ({METHOD_DESC.get(m, '').replace(chr(10), ' ')})"
TEXT = "#1f1f1d"
TEXT_SOFT = "#5f5e5a"
GRID = "#ecebe7"
# 획이 또렷한 나눔고딕을 먼저 쓰고, 없으면 맑은 고딕 (Noto Sans KR 가변 글꼴은 가장 가는 굵기로 그려져서 뺌)
FONTS = ["NanumGothic", "Malgun Gothic", "DejaVu Sans"]
SURFACE = "#ffffff"


def style_axes(ax):
    """가는 회색 가로 격자만 남기고 위·오른쪽 테두리를 없앤다."""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.set_axisbelow(True)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.tick_params(colors=TEXT_SOFT, length=0, labelsize=11)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_ylim(0, 1.2)               # 100% 막대 위에 값 글자와 구분 이름이 들어갈 자리
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])


def label_bars(ax, bars, values, errors=None, fontsize=11):
    """막대 위에 백분율 값을 적는다 (오차 막대가 있으면 그 위에)."""
    for i, (bar, value) in enumerate(zip(bars, values)):
        if pd.isna(value):
            continue
        top = value + (errors[i] if errors is not None and not pd.isna(errors[i]) else 0)
        ax.text(bar.get_x() + bar.get_width() / 2, top + 0.02, f"{value:.0%}",
                ha="center", va="bottom", fontsize=fontsize, fontweight="bold", color=TEXT)


def main_model(results):
    """AI 방법에서 가장 많이 돌린 모델 (본 실험 모델). 비교용 모델은 rq3 그래프에서만 보여 준다."""
    ai = results.loc[results["model"].ne("-")]
    return ai["model"].value_counts().idxmax() if len(ai) else None


def short_model(model):
    """'qwen2.5-coder:3b' → '3B'"""
    return str(model).split(":")[-1].upper()


def model_family(model):
    """'qwen2.5-coder:3b' → 'qwen2.5-coder'"""
    return str(model).split(":")[0]


LEVEL_KO = {"easy": "쉬움", "medium": "보통", "hard": "어려움"}


def finish(fig, path, title, subtitle, bottom=0.0):
    fig.suptitle(title, x=0.02, y=0.975, ha="left", fontsize=18, fontweight="bold", color=TEXT)
    lines = subtitle.count("\n") + 1
    fig.text(0.02, 0.915, subtitle, ha="left", va="top", fontsize=11.5, color=TEXT_SOFT, linespacing=1.5)
    fig.tight_layout(rect=(0, bottom, 1, 0.87 - 0.045 * (lines - 1)))
    fig.savefig(path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


def write_charts(results, method_table, difficulty_table, model_table, out):
    plt.rcParams["font.family"] = FONTS
    plt.rcParams["axes.unicode_minus"] = False

    seed_count, bug_count = experiment_size(results)
    run_label = f"시드 {seed_count}개, 버그 {bug_count}개"
    model = main_model(results)
    model_note = f" · AI 모델 {model_family(model)} {short_model(model)}" if model else ""

    # 본 실험 모델과 AI를 안 쓰는 방법만 (다른 모델은 rq3 그래프에서 비교)
    main = results.loc[results["model"].isin(["-", model])]
    methods = [m for m in METHOD_ORDER if m in set(main["method"])]

    # rq1: 방법별 발견율 (평균 ± 시드 간 표준편차)
    rows = method_table.reset_index()
    rows = rows.loc[rows["model"].isin(["-", model])].set_index("method").reindex(methods)
    fig, ax = plt.subplots(figsize=(9, 5.4))
    style_axes(ax)
    errors = rows["kill_rate_std"].fillna(0).tolist()
    show_err = any(e > 0 for e in errors)
    bars = ax.bar(range(len(methods)), rows["kill_rate_mean"], width=0.6,
                  color=[METHOD_COLOR[m] for m in methods], edgecolor=[METHOD_EDGE[m] for m in methods],
                  linewidth=1.4,
                  yerr=errors if show_err else None, capsize=4,
                  error_kw={"ecolor": TEXT_SOFT, "elinewidth": 1})
    label_bars(ax, bars, rows["kill_rate_mean"].tolist(), errors if show_err else None)
    ax.set_xticks(range(len(methods)), [method_tick(m) for m in methods], color=TEXT, fontsize=11.5,
                  fontweight="bold")
    ax.set_ylabel("반례 발견율", color=TEXT_SOFT, fontsize=12)
    split = sum(m in NO_EXPERT for m in methods)
    if 0 < split < len(methods):     # 문제별 경계값 생성기 없음 | 있음 구분선
        ax.axvline(split - 0.5, color=GRID, linewidth=1.5, linestyle="--")
        ax.text((split - 1) / 2, 1.14, "문제별 경계값 생성기 없음", ha="center", fontsize=11, color=TEXT_SOFT)
        ax.text(split + (len(methods) - split - 1) / 2, 1.14, "문제별 경계값 생성기 있음", ha="center",
                fontsize=11, color=TEXT_SOFT)
    note = " · 오차 막대: 시드 간 표준편차" if show_err else ""
    finish(fig, out / "rq1_bar.png", "방법별 반례 발견율",
           f"실험 ① · 같은 예산(입력 200개 또는 60초)으로 반례를 찾은 버그의 비율\n{run_label}{model_note}{note}")

    # rq2: 난이도별 발견율 (방법마다 같은 색)
    levels = [lv for lv in ["easy", "medium", "hard"] if lv in set(main["difficulty"])]
    rate = main.pivot_table(index="difficulty", columns="method", values="found", aggfunc="mean")
    count = main.drop_duplicates(["problem", "bug"]).groupby("difficulty").size()
    fig, ax = plt.subplots(figsize=(max(9, 0.65 * len(methods) * len(levels) + 1.5), 5))   # 막대 수에 맞춰 넓혀 값 글자가 겹치지 않게
    style_axes(ax)
    width = 0.8 / max(1, len(methods))
    for i, m in enumerate(methods):
        xs = [k + (i - (len(methods) - 1) / 2) * width for k in range(len(levels))]
        vals = [rate.at[lv, m] if m in rate.columns else float("nan") for lv in levels]
        bars = ax.bar(xs, vals, width=width * 0.88, color=METHOD_COLOR[m], edgecolor=METHOD_EDGE[m],
                      linewidth=1.4, label=method_legend(m))
        label_bars(ax, bars, vals, fontsize=9.5 if len(methods) > 3 else 11)
    # 어려움 구간의 TLE 버그: 무작위 입력이 작아서 '어려움'으로 분류될 뿐, 큰 입력이면 바로 드러난다
    if "hard" in levels:
        hard = main.loc[main["difficulty"].eq("hard")].drop_duplicates(["problem", "bug"])
        n_tle = int(hard["bug_type"].eq("TLE").sum())
        if n_tle:
            k = levels.index("hard")
            ax.text(k - 0.2, 0.62, f"TLE 버그 {n_tle}개 포함\n(큰 입력에서만 드러남)", ha="center",
                    fontsize=10, color=TEXT_SOFT)
    ax.set_xticks(range(len(levels)), [f"{LEVEL_KO.get(lv, lv)}\n(버그 {count.get(lv, 0)}개)" for lv in levels], color=TEXT,
                  fontsize=12, fontweight="bold")
    ax.set_ylabel("반례 발견율", color=TEXT_SOFT, fontsize=12)
    ax.legend(frameon=False, ncol=len(methods), loc="upper center", bbox_to_anchor=(0.5, -0.16),
              labelcolor=TEXT, fontsize=11)
    finish(fig, out / "rq2_difficulty.png", "버그 난이도별 반례 발견율",
           "실험 ② · 난이도: 무작위 입력 1,000개 중 틀리는 비율 (쉬움 10% 초과, 보통 1~10%, 어려움 1% 미만)"
           f"\n{run_label}{model_note}")

    # rq3: 모델 크기별 발견율과 무효 입력 비율 (서로 다른 지표라 축을 하나씩 따로 그린다)
    table = model_table.reset_index()
    if table.empty:
        return
    size = lambda name: float(short_model(name).rstrip("B") or 0)   # noqa: E731  1.5B < 3B < 7B
    models = sorted(table["model"].unique(), key=size)
    ai_methods = [m for m in METHOD_ORDER if m in set(table["method"])]
    fig, axes = plt.subplots(1, 2, figsize=(max(9, 3.2 * len(models)), 4.8), sharey=True)
    width = 0.8 / max(1, len(ai_methods))
    for ax, column, name in zip(axes, ["kill_rate", "invalid_rate"], ["발견율 (높을수록 좋음)", "무효 입력 비율 (낮을수록 좋음)"]):
        style_axes(ax)
        for i, m in enumerate(ai_methods):
            sub = table.loc[table["method"].eq(m)].set_index("model").reindex(models)
            xs = [k + (i - (len(ai_methods) - 1) / 2) * width for k in range(len(models))]
            bars = ax.bar(xs, sub[column], width=width * 0.88, color=METHOD_COLOR[m],
                          edgecolor=METHOD_EDGE[m], linewidth=1.4, label=method_legend(m))
            label_bars(ax, bars, sub[column].tolist())
        ax.set_xticks(range(len(models)), [short_model(x) for x in models], color=TEXT, fontsize=12,
                      fontweight="bold")
        ax.set_title(name, fontsize=13, fontweight="bold", color=TEXT, loc="left")
        ax.set_xlabel("AI 모델 크기 (매개변수 수, B = 10억 개)", color=TEXT_SOFT, fontsize=11)
    fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, ncol=len(ai_methods), loc="lower center",
               bbox_to_anchor=(0.5, 0.0), labelcolor=TEXT, fontsize=11)
    seeds, bugs = model_table.attrs.get("size", (0, 0))
    finish(fig, out / "rq3_model.png", "AI 모델 크기별 반례 발견율과 무효 입력 비율",
           f"실험 ③ · {model_family(models[0])} · 세 모델이 모두 돌린 같은 버그 {bugs}개(무작위 표본), 시드 {seeds}개\n"
           "무효 입력: AI가 만든 입력 중 문제 규칙에 안 맞아 버려진 비율"
           + (" · hybrid는 경계값 생성기가 함께 돌아 모두 100%" if "hybrid" in ai_methods else ""), bottom=0.1)


def write_summary(results, inputs, git_tags, out):
    seed_count, bug_count = experiment_size(results)
    methods = sorted(results["method"].dropna().unique())
    input_text = ", ".join(f"`{Path(path).name}`" for path in inputs)
    tag_text = ", ".join(f"`{tag}`" for tag in git_tags) or "기록 없음"
    method_text = ", ".join(f"`{method}`" for method in methods)
    models = sorted(m for m in results["model"].dropna().unique() if m != "-")
    model_text = ", ".join(f"`{m}`" for m in models) or "없음"

    lines = [
        "# 실험 결과 요약",
        "",
        f"- 입력 파일: {input_text}",
        f"- Git 태그: {tag_text}",
        f"- 시드 수: {seed_count}개",
        f"- 버그 수: {bug_count}개",
        f"- 방법 {len(methods)}개: {method_text}",
        f"- AI 모델 {len(models)}개: {model_text}",
    ]
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="실험 결과를 요약합니다.")
    parser.add_argument("inputs", nargs="+", help="입력 JSONL 파일")
    parser.add_argument("--out", default="results", help="결과를 저장할 폴더")
    args = parser.parse_args()

    frames = [pd.read_json(path, lines=True) for path in args.inputs]
    results = pd.concat(frames, ignore_index=True)
    git_tags = sorted(
        tag for tag in results["git_tag"].dropna().astype(str).unique() if tag
    )
    results = results.loc[results["error"].fillna("").eq("")]

    results = results.assign(
        model=results["model"].fillna("-"),
        hit_exec=results["first_hit_exec"].where(results["found"]),
    )

    group_keys = ["method", "model"]
    seed_rates = results.groupby(group_keys + ["seed"])["found"].mean()
    rates_by_method = seed_rates.groupby(level=group_keys)

    table = rates_by_method.mean().rename("kill_rate_mean").to_frame()
    table["kill_rate_std"] = rates_by_method.std(ddof=0)

    runs_by_method = results.groupby(group_keys)
    table["first_hit_exec_median"] = runs_by_method["hit_exec"].median()
    table["runs"] = runs_by_method.size()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "rq1_kill_rate.csv")

    breakdowns = {
        "bug_type": "rq2_by_type.csv",
        "difficulty": "rq2_by_difficulty.csv",
        "bug_source": "by_source.csv",
    }
    breakdown_tables = {}
    for column, filename in breakdowns.items():
        # 모델이 여러 개인 결과를 함께 넣어도 섞이지 않게 방법과 모델로 나눈다
        breakdown = results.pivot_table(
            index=column,
            columns=["method", "model"],
            values="found",
            aggfunc="mean",
        )
        breakdown.columns = [method_model_label(m, mo) for m, mo in breakdown.columns]
        breakdown.to_csv(out / filename)
        breakdown_tables[column] = breakdown

    model_table = write_model_summary(results, out)

    found_results = results.loc[results["found"]]
    size_columns = ["cex_size_raw", "cex_size_min"]
    minimize_table = found_results.groupby(["method", "model"])[size_columns].median()
    minimize_table.to_csv(out / "minimize.csv")

    write_charts(results, table, breakdown_tables["difficulty"], model_table, out)
    write_summary(results, args.inputs, git_tags, out)


if __name__ == "__main__":
    main()