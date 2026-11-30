"""보고서·발표용 구조 그림 4개를 그린다: 파이프라인, 모듈 구조, 웹 구조, DB 스키마.

    python docs/make_figures.py        # docs/figures/*.png

색 규칙(결과 그래프와 같은 파스텔 + 진한 테두리):
  주황 = AI가 만든 것(틀릴 수 있음), 파랑 = 규칙·실행으로 확인한 것, 초록 = 저장·웹, 회색 = 외부·입출력.
그림은 보고서 본문 폭(약 16cm)에 줄여 넣어도 글자가 8pt 이상 되도록 크기와 글자를 맞췄다.
"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
IPU = 0.07                         # 그림 좌표 1단위 = 0.07인치 (가로 140단위 ≈ 25cm)
PT = 1 / (72 * IPU)                # 글자 1pt가 좌표로 몇 단위인지
TEXT, SOFT = "#1f1f1d", "#45443f"
ARROW = "#55544f"
AI = ("#fde3d6", "#d9673a")        # 채우기, 테두리
RULE = ("#dcebfc", "#3f7fcc")
STORE = ("#d8f2e7", "#2f9e74")
EXT = ("#f1f0ec", "#8a8984")
FONTS = ["NanumGothic", "Malgun Gothic", "DejaVu Sans"]
have = {f.name for f in font_manager.fontManager.ttflist}
plt.rcParams["font.family"] = [f for f in FONTS if f in have] or ["DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def canvas(w, h, title, subtitle):
    fig = plt.figure(figsize=(w * IPU, h * IPU), dpi=250)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    ax.text(2, h - 2.5, title, fontsize=17, fontweight="bold", color=TEXT, va="top")
    ax.text(2, h - 7.6, subtitle, fontsize=11.5, color=SOFT, va="top", linespacing=1.45)
    return fig, ax


def box(ax, x, y, w, h, text, style, size=13, dashed=False):
    """첫 줄은 굵은 제목, 나머지 줄은 설명. 둘을 한 묶음으로 상자 가운데에 둔다."""
    fill, edge = style
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=fill, ec=edge,
                                lw=2, ls="--" if dashed else "-"))
    lines = text.split("\n")
    cx, cy = x + w / 2, y + h / 2
    if len(lines) == 1:
        ax.text(cx, cy, text, ha="center", va="center", fontsize=size, fontweight="bold", color=TEXT)
        return
    sub = size - 2
    th, lh = size * 1.25 * PT, sub * 1.4 * PT
    rest = lh * (len(lines) - 1)
    total = th + 1.0 + rest
    ax.text(cx, cy + total / 2 - th / 2, lines[0], ha="center", va="center", fontsize=size, fontweight="bold",
            color=TEXT)
    ax.text(cx, cy - total / 2 + rest / 2, "\n".join(lines[1:]), ha="center", va="center", fontsize=sub,
            color=SOFT, linespacing=1.4)


def arrow(ax, p, q, color=ARROW, rad=0.0, dashed=False, lw=1.8):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=16, lw=lw, color=color,
                                 connectionstyle=f"arc3,rad={rad}", ls="--" if dashed else "-",
                                 shrinkA=1, shrinkB=1))


def label(ax, x, y, text, color=SOFT, size=11, **kw):
    ax.text(x, y, text, va="center", fontsize=size, color=color,
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none"), **{"ha": "center", **kw})


def legend(ax, x, y, items, gap=34):
    for i, (style, text) in enumerate(items):
        ax.add_patch(FancyBboxPatch((x + i * gap, y), 3.4, 2.6, boxstyle="round,pad=0,rounding_size=0.5",
                                    fc=style[0], ec=style[1], lw=1.6))
        ax.text(x + i * gap + 4.6, y + 1.3, text, fontsize=11.5, color=SOFT, va="center")


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(os.path.join(OUT, name), facecolor="white")
    plt.close(fig)
    print("saved", os.path.join(OUT, name))


def poly(ax, pts, color=ARROW, dashed=False, head=True, lw=1.8):
    """꺾은선 화살표: 점들을 직선으로 잇고 마지막 구간에만 화살촉."""
    ls = (0, (5, 3)) if dashed else "-"
    xs, ys = zip(*pts)
    ax.plot(xs[:-1] + (xs[-1],), ys[:-1] + (ys[-1],), color=color, lw=lw, ls=ls, solid_capstyle="butt",
            zorder=1)
    if head:
        ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>", mutation_scale=16, lw=0, color=color,
                                     shrinkA=0, shrinkB=0, zorder=2))


def lane(ax, y0, y1, title, style, w=140, bottom=False):
    ax.add_patch(plt.Rectangle((0, y0), w, y1 - y0, fc=style[0], ec="none", alpha=0.35, zorder=0))
    ax.plot([0, w], [y1, y1], color=style[1], lw=1, alpha=0.6, zorder=0)
    ax.text(2, y0 + 2.6 if bottom else y1 - 2.6, title, fontsize=11.5, fontweight="bold", color=style[1], va="center")


def pipeline():
    fig, ax = canvas(140, 74, "반례를 찾는 과정",
                     "틀린 코드를 넣으면, 그 코드가 틀리는 입력(반례)을 찾아 보여 준다.\n"
                     "AI는 위 칸의 일만 한다. 반례인지는 아래 칸에서 코드를 실제로 실행해 보고 정한다.")
    lane(ax, 39, 58, "AI가 하는 일 (틀릴 수 있음)", AI)
    lane(ax, 10, 35, "프로그램이 확인하는 일 (AI 관여 없음)", RULE, bottom=True)
    w, h = 19, 13.5
    col = [2, 25, 48, 71, 94, 118]
    ya, yr = 40.5, 17
    ma, mr = ya + h / 2, yr + h / 2
    s = 12.5
    box(ax, col[0], ya, w, h, "① 입력 만들기\n무작위·경계값·\nAI가 입력 제안", AI, size=s)
    box(ax, col[1], yr, w, h, "② 규칙 검사\n문제 조건에 안\n맞으면 버림", RULE, size=s)
    box(ax, col[2], yr, w, h, "③ 실행 비교\n정답 코드와\n출력을 비교", RULE, size=s)
    box(ax, col[3], yr, w, h, "④ 반례 줄이기\n더 작은 입력으로\n줄여 보기 쉽게", RULE, size=s)
    box(ax, col[4], yr, w, h, "⑤ 원인 확정\n시간 초과·실행\n오류·출력 형식", RULE, size=s)
    box(ax, col[4], ya, w, h, "⑤ 원인 설명\nAI가 원인과\n의심 줄을 추정", AI, size=s)
    box(ax, col[5], yr, 20, ya + h - yr, "결과 화면\n반례 입력\n정답 · 실제 출력\n실행 따라가기\n확정된 원인\nAI 설명", EXT, size=s)
    poly(ax, [(col[0] + w / 2, ya), (col[0] + w / 2, mr), (col[1], mr)])
    poly(ax, [(col[1] + w, mr), (col[2], mr)])
    label(ax, col[1] + w + 2, mr + 2.6, "통과", size=10.5)
    poly(ax, [(col[2] + w, mr), (col[3], mr)])
    label(ax, col[2] + w + 2, mr + 2.6, "다름", size=10.5)
    poly(ax, [(col[3] + w, mr), (col[4], mr)])
    poly(ax, [(col[3] + w / 2, yr + h), (col[3] + w / 2, ma), (col[4], ma)])
    poly(ax, [(col[4] + w, mr), (col[5], mr)])
    poly(ax, [(col[4] + w, ma), (col[5], ma)])
    # 되먹임
    poly(ax, [(col[2] + w / 2, yr + h), (col[2] + w / 2, ma), (col[1] + w / 2, ma)], color=AI[1], dashed=True,
         head=False)
    poly(ax, [(col[1] + w / 2, yr + h), (col[1] + w / 2, ma), (col[0] + w, ma)], color=AI[1], dashed=True)
    label(ax, (col[1] + col[2] + w) / 2, ma + 2.8, "버린 이유·통과한 입력을 알려 주고 다시 제안받음", color=AI[1],
          size=10.5)
    # 예시
    ax.plot([2, 138], [7.5, 7.5], color="#e4e3df", lw=1)
    ax.text(2, 3.8, "예)", fontsize=11, fontweight="bold", color=TEXT, va="center")
    ax.text(7, 3.8, "구간 합 문제에서 입력 「2 2 / -1 0」 →  정답 코드는 -1, 제출 코드는 0을 출력  →  출력이 달라 반례로 채택",
            fontsize=11, color=SOFT, va="center")
    save(fig, "pipeline.png")


def modules():
    fig, ax = canvas(140, 83, "모듈 구조",
                     "코드는 위에서 아래로 부른다. 웹·실험·도구·명령줄 네 곳이 모두 같은 반례 찾기 흐름(src/pipeline.py)을 쓴다.")
    legend(ax, 2, 69.5, [(AI, "AI를 부르는 모듈"), (RULE, "실행·검사"), (STORE, "웹"), (EXT, "실험·도구")], gap=32)
    g = 24
    layers = [(56, "쓰는 곳"), (40, "전체 흐름"), (22, "단계별 기능"), (4, "공통 기능")]
    for y, name in layers:
        ax.text(2, y + 4.5, name, fontsize=12.5, fontweight="bold", color=SOFT, va="center")
    for y in (52.5, 35.5, 18.5):
        ax.plot([2, 138], [y, y], color="#e4e3df", lw=1, zorder=0)
    w4 = 26
    xs4 = [g + i * (w4 + 2.7) for i in range(4)]
    for x, t, s in zip(xs4, ["web/\n웹 화면", "eval/\n실험 실행·집계", "tools/\n검증 도구", "명령줄\npython -m src.pipeline"],
                       [STORE, EXT, EXT, EXT]):
        box(ax, x, 56, w4, 9, t, s, size=12)
    px, pw = 61, 40
    box(ax, px, 40, pw, 9, "src/pipeline.py\n반례 찾기 전체 흐름", RULE, size=12.5)
    cx = px + pw / 2
    bus = 52.5
    for x in xs4:
        poly(ax, [(x + w4 / 2, 56), (x + w4 / 2, bus)], head=False)
    poly(ax, [(xs4[0] + w4 / 2, bus), (xs4[-1] + w4 / 2, bus)], head=False)
    poly(ax, [(cx, bus), (cx, 49)])
    w5 = 17
    xs5 = [g + i * (w5 + 2.4) for i in range(6)]
    names = ["gen_basic.py\n무작위·경계값", "judge.py\n정답과 비교", "minimize.py\n반례 줄이기",
             "stepper.py\n실행 따라가기", "gen_llm.py\nAI 입력 요청", "diagnose.py\n원인 판단·설명"]
    bus2 = 35.5
    poly(ax, [(cx, 40), (cx, bus2)], head=False)
    poly(ax, [(xs5[0] + w5 / 2, bus2), (xs5[-1] + w5 / 2, bus2)], head=False)
    for x, t, s in zip(xs5, names, [RULE, RULE, RULE, RULE, AI, AI]):
        box(ax, x, 22, w5, 9, t, s, size=11)
        poly(ax, [(x + w5 / 2, bus2), (x + w5 / 2, 31)])
    c = {k: xs5[i] + w5 / 2 for i, k in enumerate(["basic", "judge", "min", "step", "gen", "diag"])}
    for t, x, s in [("runner.py\n코드 실행 (6개 언어)", c["judge"], RULE), ("problem.py\n문제·입력 규칙", c["min"], RULE),
                    ("llm.py\nAI 모델 호출", (c["gen"] + c["diag"]) / 2, AI)]:
        box(ax, x - w5 / 2, 4, w5 + 2, 9, t, s, size=11)
    gray = "#8f8e89"
    poly(ax, [(c["judge"], 22), (c["judge"], 13)], color=gray)
    poly(ax, [(c["min"], 22), (c["min"], 13)], color=gray)
    poly(ax, [(c["gen"], 22), (c["gen"], 17.5), (c["gen"] + 4, 17.5), (c["gen"] + 4, 13)], color=AI[1])
    poly(ax, [(c["diag"], 22), (c["diag"], 17.5), (c["diag"] - 4, 17.5), (c["diag"] - 4, 13)], color=AI[1])
    save(fig, "modules.png")


def web_arch():
    fig, ax = canvas(140, 72, "웹 구조",
                     "제출하면 바로 응답하고, 반례 찾기는 뒤에서 하나씩 처리한다.\n"
                     "CPU 한 대에서 AI를 여러 개 동시에 돌리면 모두 느려지기 때문이다.")
    y, h = 34, 16
    m = y + h / 2
    s = 12.5
    box(ax, 2, y, 21, h, "브라우저\n사용자 화면", EXT, size=s)
    box(ax, 32, y, 24, h, "웹 서버\nFlask\n(web/app.py)", STORE, size=s)
    box(ax, 65, y, 24, h, "작업 처리기\n대기열에서 하나씩\n(web/jobs.py)", RULE, size=s)
    box(ax, 98, y, 22, h, "반례 찾기\n엔진\n(src/pipeline.py)", RULE, size=s)
    box(ax, 125, y, 13, h, "AI 모델\nOllama", AI, size=12)
    box(ax, 32, 8, 57, 12, "데이터베이스 (SQLite)\n제출 · 작업 · 사용자 실험 기록", STORE, size=s)

    def num(x, yy, n):
        ax.text(x, yy, n, ha="center", va="center", fontsize=12, fontweight="bold", color=TEXT,
                bbox=dict(boxstyle="circle,pad=0.12", fc="white", ec="#b9b8b2", lw=1))
    poly(ax, [(23, m + 3), (32, m + 3)])
    num(27.5, m + 6.3, "1")
    poly(ax, [(32, m - 3), (23, m - 3)])
    num(27.5, m - 6.3, "6")
    poly(ax, [(56, m), (65, m)])
    num(60.5, m + 3.3, "2")
    poly(ax, [(89, m), (98, m)])
    num(93.5, m + 3.3, "3")
    poly(ax, [(120, m), (125, m)])
    num(122.5, m + 3.3, "4")
    poly(ax, [(40, y), (40, 20)])
    num(37, 27, "1")
    poly(ax, [(48, 20), (48, y)])
    num(51, 27, "6")
    poly(ax, [(77, y), (77, 20)])
    num(80, 27, "5")
    steps = ["코드를 제출하면 DB에 저장", "작업을 대기열에 넣고 바로 응답", "하나씩 꺼내 반례 찾기 실행",
             "필요할 때 AI 모델에 질문", "진행률과 결과를 DB에 기록", "화면이 1초마다 진행 상황을 조회"]
    for i, t in enumerate(steps):
        yy = 25 - i * 3.6
        ax.text(98, yy, f"{i + 1}", fontsize=11, fontweight="bold", color=TEXT, va="center", ha="center",
                bbox=dict(boxstyle="circle,pad=0.12", fc="white", ec="#b9b8b2", lw=1))
        ax.text(101.5, yy, t, fontsize=11, color=SOFT, va="center")
    save(fig, "web_arch.png")


def db_schema():
    fig, ax = canvas(140, 74, "DB 스키마 (SQLite)",
                     "웹이 쓰는 표 3개. 제출(submission) 하나마다 반례 찾기 작업(job)이 하나 생긴다. study_session은 예비 사용 평가 기록이다.")
    tables = [
        (2, "submission", "제출", [("id", "기본키"), ("problem_id", "문제 번호"), ("code", "제출 코드"),
                                  ("lang", "언어"), ("method", "찾기 방법"), ("model", "AI 모델"),
                                  ("source", "web / study"), ("subject", "피험자 ID"), ("created_at", "제출 시각")]),
        (49, "job", "반례 찾기 작업", [("id", "기본키"), ("submission_id", "제출 (외래키)"), ("status", "진행 상태"),
                                  ("done, total", "확인한 입력 수"), ("result_json", "반례 · 진단 결과"), ("error", "실패 이유"),
                                  ("started_at", "시작 시각"), ("finished_at", "끝난 시각")]),
        (96, "study_session", "사용자 실험", [("id", "기본키"), ("subject", "피험자 ID"), ("task_order", "과제 순서"),
                                           ("problem_id", "문제 번호"), ("bug_file", "버그 코드"),
                                           ("condition", "tool / none"), ("opened_at", "과제 시작"),
                                           ("answered_at", "답한 시각"), ("answer_text", "적은 원인"),
                                           ("gave_up", "포기 여부"), ("used_tool_count", "도구 사용 횟수")]),
    ]
    row, w, top = 4.5, 42, 54
    for x, name, desc, cols in tables:
        body = row * len(cols) + 1.5
        ax.add_patch(FancyBboxPatch((x, top - body), w, body + 7, boxstyle="round,pad=0,rounding_size=1",
                                    fc="white", ec=STORE[1], lw=2))
        ax.add_patch(FancyBboxPatch((x, top), w, 7, boxstyle="round,pad=0,rounding_size=1", fc=STORE[0],
                                    ec=STORE[1], lw=2))
        ax.text(x + 2, top + 3.5, name, fontsize=13.5, fontweight="bold", color=TEXT, va="center")
        ax.text(x + w - 2, top + 3.5, desc, fontsize=11, color=SOFT, va="center", ha="right")
        for i, (col, note) in enumerate(cols):
            yy = top - row * (i + 0.5) - 0.75
            if i % 2:
                ax.add_patch(plt.Rectangle((x + 0.8, yy - row / 2), w - 1.6, row, fc="#f4faf7", ec="none"))
            key = col in ("id", "submission_id")
            ax.text(x + 2, yy, col, fontsize=11.5, fontweight="bold" if key else "normal", color=TEXT, va="center")
            ax.text(x + w - 2, yy, note, fontsize=11, color=SOFT, va="center", ha="right")
    y_fk, y_id = top - row * 1.5 - 0.75, top - row * 0.5 - 0.75
    arrow(ax, (49, y_fk), (44, y_id), color=STORE[1], lw=2)
    label(ax, 46.5, y_fk - 3.5, "1:1", color=STORE[1], size=11)
    save(fig, "db_schema.png")


if __name__ == "__main__":
    pipeline()
    modules()
    web_arch()
    db_schema()
