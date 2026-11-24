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


def save_rate_chart(fig, ax, path, title, xlabel, ylabel, labels):
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_xticks(range(len(labels)), labels)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylim(bottom=0)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def add_grouped_bars(ax, data):
    if data.shape[1] == 0:
        return
    width = 0.8 / data.shape[1]
    for index, column in enumerate(data.columns):
        offset = (index - (data.shape[1] - 1) / 2) * width
        positions = [position + offset for position in range(len(data))]
        ax.bar(positions, data[column], width=width, label=column)


def write_charts(results, method_table, difficulty_table, model_table, out):
    plt.rcParams["font.family"] = ["Malgun Gothic", "DejaVu Sans"]

    seed_count, bug_count = experiment_size(results)
    run_label = f"시드 {seed_count}개, 버그 {bug_count}개"

    labels = method_model_labels(method_table.index)
    fig, ax = plt.subplots(figsize=(max(8, len(labels) * 1.5), 5))
    ax.bar(
        range(len(labels)),
        method_table["kill_rate_mean"],
        yerr=method_table["kill_rate_std"],
        capsize=4,
        label="평균 발견율 ± 표준편차",
    )
    save_rate_chart(
        fig, ax, out / "rq1_bar.png",
        f"방법별 발견율 ({run_label})", "방법과 모델", "발견율", labels,
    )

    difficulties = [
        level for level in ["easy", "medium", "hard"]
        if level in difficulty_table.index
    ]
    fig, ax = plt.subplots(figsize=(8, 5))
    add_grouped_bars(ax, difficulty_table.reindex(difficulties))
    save_rate_chart(
        fig, ax, out / "rq2_difficulty.png",
        f"난이도별 발견율 ({run_label})", "난이도", "발견율", difficulties,
    )

    model_rates = model_table[["kill_rate", "invalid_rate"]].rename(
        columns={"kill_rate": "발견율", "invalid_rate": "무효 입력 비율"}
    )
    labels = method_model_labels(model_rates.index)
    fig, ax = plt.subplots(figsize=(max(8, len(labels) * 1.5), 5))
    add_grouped_bars(ax, model_rates)
    save_rate_chart(
        fig, ax, out / "rq3_model.png",
        f"모델별 발견율과 무효 입력 비율 ({run_label})",
        "방법과 모델", "비율", labels,
    )


def write_summary(results, inputs, git_tags, out):
    seed_count, bug_count = experiment_size(results)
    methods = sorted(results["method"].dropna().unique())
    input_text = ", ".join(f"`{Path(path).name}`" for path in inputs)
    tag_text = ", ".join(f"`{tag}`" for tag in git_tags) or "기록 없음"
    method_text = ", ".join(f"`{method}`" for method in methods)

    lines = [
        "# 실험 결과 요약",
        "",
        f"- 입력 파일 — {input_text}",
        f"- Git 태그 — {tag_text}",
        f"- 시드 수 — {seed_count}개",
        f"- 버그 수 — {bug_count}개",
        f"- 방법 {len(methods)}개 — {method_text}",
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