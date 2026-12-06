"""WhyWrong 웹 서버 (Flask + SQLite).

실행:  python -m web.app   →  http://127.0.0.1:5000

화면
  /                         문제 목록
  /submit/<pid>             코드 붙여넣기 → 반례 찾기
  /jobs/<id>                진행 막대 → 결과
  /history                  제출 기록
  /study/<subject>/<order>  사용자 실험 과제 (docs/user_study_kit/assignment.csv)
  /study/export             사용자 실험 기록 csv
API
  GET  /api/problems
  POST /api/submit          {problem_id, code, method, model, source?, subject?} → {job_id}
  GET  /api/jobs/<id>       {status, done, total} 또는 {status: "done", result: {...}}
  POST /api/study/start     {subject, order}
  POST /api/study/tool      {subject, order}           (도구 사용 횟수 +1)
  POST /api/study/answer    {subject, order, answer, gave_up}
"""
from __future__ import annotations

import csv
import io
import json
import mimetypes
import os
import re

mimetypes.add_type("font/woff2", ".woff2")   # Windows에 등록이 없으면 글꼴이 octet-stream으로 나간다
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from flask import Flask, Response, abort, jsonify, redirect, render_template, request, url_for  # noqa: E402
from markupsafe import Markup, escape  # noqa: E402

from src.llm import DEFAULT_MODEL, installed_models  # noqa: E402
from src.llm import is_available as llm_available  # noqa: E402
from src.pipeline import LLM_METHODS, TYPE_KO  # noqa: E402
from src.problem import list_problems, load_problem  # noqa: E402
from src.runner import LANGS, available_langs  # noqa: E402

from . import jobs  # noqa: E402
from .jobs import enqueue  # noqa: E402
from .models import Job, StudySession, Submission, add_missing_columns, db, now  # noqa: E402

STUDY_KIT = os.path.join(ROOT, "docs", "user_study_kit")
ASSIGNMENT = os.path.join(STUDY_KIT, "assignment.csv")
METHODS = ["hybrid", "llm_random", "random", "edge", "llm"]
METHOD_KO = {"hybrid": "AI + 경계값 + 무작위 (추천)", "llm_random": "AI + 무작위", "random": "무작위", "edge": "경계값",
             "llm": "AI만"}
# 실험에 쓴 모델. Ollama가 꺼져 있어도 이 셋은 선택지에 둔다 (찾기를 누르면 그때 "Ollama가 꺼져 있음" 안내).
MODELS = ["qwen2.5-coder:1.5b", "qwen2.5-coder:3b", "qwen2.5-coder:7b"]
# 모델 선택 화면의 꼬리표와 한 줄 안내 (근거: 실험 ③ results/main/rq3_model_size.csv)
MODEL_INFO = {
    "qwen2.5-coder:1.5b": ("빠름", "가장 빠르지만 원인 설명을 영어로 쓰는 경우가 있습니다."),
    "qwen2.5-coder:3b": ("추천", "실험에 사용한 기본 모델입니다. 메모리를 약 3GB 사용합니다."),
    "qwen2.5-coder:7b": ("느림", "입력 규칙을 가장 잘 지키지만 3B보다 느리고 메모리를 약 6GB 사용합니다."),
}
OTHER_MODEL_NOTE = "모델에 따라 형식에 맞지 않는 답이 많아 입력이 버려지거나, 원인 설명이 영어로 나올 수 있습니다."
NO_AI = "none"       # 모델 선택의 'AI 쓰지 않음': AI 없이 반례와 실행으로 확정되는 원인만 (AI가 입력을 만드는 방법에는 못 고름)
MAX_CODE = 100_000   # 글자 수. 반례 찾기 대상은 알고리즘 풀이 한 파일이라 이보다 클 일이 없다.
STUDY_METHOD, STUDY_MODEL = "hybrid", "qwen2.5-coder:3b"   # 사용자 실험 설정 (1.5B는 원인 설명을 영어로 쓰는 경우가 있어 3B)


def model_choices() -> list[str]:
    """실험 모델 셋 + 이 PC의 Ollama에 설치된 다른 모델 (임베딩 전용 모델은 llm.installed_models에서 이미 뺌)."""
    return MODELS + [m for m in installed_models() if m not in MODELS]


def model_label(m: str) -> str:
    """선택지 이름: 모델 이름 그대로, 실험 모델에는 꼬리표 (예: 'qwen2.5-coder:3b (추천)')."""
    return f"{m} ({MODEL_INFO[m][0]})" if m in MODEL_INFO else m


def model_note(m: str) -> str:
    return MODEL_INFO[m][1] if m in MODEL_INFO else OTHER_MODEL_NOTE


def glue(html, n: int = 2) -> Markup:
    """마지막 낱말 n+1개를 줄바꿈 없는 공백(&nbsp;)으로 붙인다: 문단 끝 줄에 낱말 한두 개만 남지 않게 ("…최댓값을 / 구한다.").
    태그 안의 공백은 건드리지 않는다. 첫 줄은 상자 폭을 다 쓰고 끝 줄만 최소 세 낱말이 된다."""
    s, out, depth = str(html), [], 0
    for ch in reversed(s):
        if ch == ">":
            depth += 1
        elif ch == "<":
            depth -= 1
        if ch == " " and depth == 0 and n > 0:
            out.append("&nbsp;")
            n -= 1
        else:
            out.append(ch)
    return Markup("".join(reversed(out)))


def md_lite(text: str) -> Markup:
    """problem.md에서 쓰는 형식만 HTML로: ## 소제목, - 목록, **굵게**, ``` 코드 블록. 첫 줄 # 제목은 화면 제목과 겹쳐 뺀다.
    shortcut: 표·링크·중첩 목록은 처리하지 않음, 문제 설명에 그런 형식이 들어오면 markdown 라이브러리로 교체."""
    out, in_code, in_list = [], False, False
    for line in (text or "").split("\n"):
        if line.strip().startswith("```"):
            if in_list:
                out.append("</ul>"); in_list = False
            out.append("</pre>" if in_code else "<pre>")
            in_code = not in_code
            continue
        if in_code:
            out.append(str(escape(line)) + "\n")
            continue
        body = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", str(escape(line)))
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>"); in_list = True
            out.append(f"<li>{glue(body[2:])}</li>")
            continue
        if in_list:
            out.append("</ul>"); in_list = False
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            out.append(f"<h4>{body[3:]}</h4>")
        elif line.strip():
            out.append(f"<p>{glue(body)}</p>")
    if in_list:
        out.append("</ul>")
    if in_code:
        out.append("</pre>")
    return Markup("".join(out))


def create_app(db_url: str | None = None) -> Flask:
    app = Flask(__name__, instance_path=os.path.join(ROOT, "instance"))
    os.makedirs(app.instance_path, exist_ok=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = db_url or os.environ.get(
        "WHYWRONG_DB_URL", "sqlite:///" + os.path.join(app.instance_path, "whywrong.db"))
    app.config["JSON_AS_ASCII"] = False
    db.init_app(app)
    app.add_template_filter(md_lite, "md")
    app.add_template_filter(glue, "glue")
    with app.app_context():
        db.create_all()
        add_missing_columns()
        jobs.close_orphans()
    # 이 PC에 컴파일러·런타임이 있는 언어만 고를 수 있게 한다 (서버 시작 때 한 번 확인)
    langs = available_langs()

    @app.context_processor
    def _globals():
        return {"TYPE_KO": TYPE_KO, "METHODS": METHODS, "METHOD_KO": METHOD_KO, "model_choices": model_choices,
                "model_label": model_label, "model_note": model_note, "MODELS": MODELS,
                "DEFAULT_MODEL": DEFAULT_MODEL, "NO_AI": NO_AI, "AI_METHODS": sorted(LLM_METHODS),
                "LANGS": LANGS, "AVAILABLE_LANGS": langs}

    # ------------------------------------------------------------------ 화면
    @app.get("/")
    def index():
        return render_template("index.html", problems=list_problems())

    @app.get("/submit/<pid>")
    def submit_page(pid):
        try:
            p = load_problem(pid)
        except KeyError:
            abort(404)
        # 결과 화면의 "다시 찾기"(?again=<작업 번호>)로 왔으면 그때 낸 코드·언어·방법·모델을 채운다
        prev = {}
        again = request.args.get("again", type=int)
        job = db.session.get(Job, again) if again else None
        if job and job.submission.problem_id == p.id:
            s = job.submission
            prev = {"code": s.code, "lang": s.lang, "method": s.method, "model": s.model or NO_AI}
        return render_template("submit.html", p=p, ollama_ok=llm_available(), **prev)

    @app.get("/jobs/<int:job_id>")
    def job_page(job_id):
        job = db.session.get(Job, job_id) or abort(404)
        sub = job.submission
        return render_template("job.html", job=job, sub=sub, title=load_problem(sub.problem_id).title)

    @app.get("/history")
    def history():
        subs = Submission.query.order_by(Submission.id.desc()).limit(200).all()
        rows = []
        for s in subs:
            res = json.loads(s.job.result_json) if s.job and s.job.result_json else {}
            rows.append({"s": s, "job": s.job, "found": res.get("found"), "fail": res.get("fail_status"),
                         "type": res.get("diag_type"), "diag_failed": bool(res.get("diag_error"))})
        return render_template("history.html", rows=rows)

    @app.get("/study/<subject>/<int:order>")
    def study_page(subject, order):
        tasks = _assignment(subject)
        if not tasks:
            abort(404, f"배정표에 피험자 {subject}가 없습니다: {ASSIGNMENT}")
        if order < 1:
            abort(404, "과제 번호는 1부터 시작합니다.")
        if order > len(tasks):
            return render_template("study_done.html", subject=subject)
        t = tasks[order - 1]
        p = load_problem(t["problem"])
        with open(os.path.join(p.bugs_dir, t["bug"]), encoding="utf-8") as f:
            code = f.read()
        return render_template("study.html", subject=subject, order=order, total=len(tasks), task=t, p=p, code=code,
                               study_method=STUDY_METHOD, study_model=STUDY_MODEL)

    @app.get("/study/export")
    def study_export():
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["subject", "order", "problem", "bug", "condition", "seconds", "gave_up", "used_tool_count",
                    "answer", "opened_at", "answered_at"])
        for s in StudySession.query.order_by(StudySession.subject, StudySession.task_order).all():
            w.writerow([s.subject, s.task_order, s.problem_id, s.bug_file, s.condition, s.seconds, int(s.gave_up),
                        s.used_tool_count, s.answer_text or "", s.opened_at, s.answered_at])
        return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=study_sessions.csv"})

    ERROR_KO = {400: "요청 형식이 올바르지 않습니다.", 404: "페이지를 찾을 수 없습니다.",
                405: "이 주소는 그 방식으로 쓸 수 없습니다 (예: 제출은 POST만).", 500: "서버 안에서 오류가 났습니다. 다시 시도해 주세요."}

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(405)
    @app.errorhandler(500)
    def _error(e):
        code = getattr(e, "code", 500) or 500
        # abort(코드, "직접 쓴 안내")는 그대로, Werkzeug 기본 영어 문구는 한국어로 바꾼다
        msg = e.description if getattr(e, "description", None) not in (None, type(e).description) else ERROR_KO.get(code, "")
        if request.path.startswith("/api/"):
            return jsonify({"error": msg}), code
        return render_template("error.html", code=code, msg=msg), code

    # ------------------------------------------------------------------ API
    @app.get("/api/problems")
    def api_problems():
        return jsonify([{"id": i, "title": t} for i, t in list_problems()])

    @app.post("/api/submit")
    def api_submit():
        if request.is_json and request.get_json(silent=True) is None:
            return jsonify({"error": "요청 형식이 올바르지 않습니다 (JSON을 읽을 수 없음)."}), 400
        d = request.get_json(force=True, silent=True) or request.form
        if not hasattr(d, "get"):
            return jsonify({"error": "요청 형식이 올바르지 않습니다."}), 400
        pid, code = d.get("problem_id", ""), d.get("code", "")
        method = d.get("method", "hybrid")
        model = d.get("model") or DEFAULT_MODEL   # AI를 안 쓰는 방법도 원인 진단에는 이 모델을 쓴다 ('AI 쓰지 않음'은 아래)
        lang = d.get("lang") or "python"
        if not all(isinstance(v, str) for v in (pid, code, method, lang)) or not isinstance(model, (str, type(None))):
            return jsonify({"error": "요청 형식이 올바르지 않습니다 (값은 문자열이어야 합니다)."}), 400
        try:
            p = load_problem(pid)
        except KeyError:
            return jsonify({"error": f"문제를 찾을 수 없음: {pid}"}), 404
        err = ("코드가 비어 있습니다." if not code.strip()
               else f"코드가 너무 깁니다 ({len(code):,}자, 최대 {MAX_CODE:,}자)." if len(code) > MAX_CODE
               else f"지원하지 않는 방법: {method}" if method not in METHODS
               else f"'{METHOD_KO[method].replace(' (추천)', '')}' 방법은 AI가 입력을 만들어서 AI 모델을 골라야 합니다."
               if model == NO_AI and method in LLM_METHODS
               else f"이 PC에 없는 모델: {model}" if model != NO_AI and model not in model_choices()
               else f"이 PC에서 쓸 수 없는 언어: {lang}" if lang not in langs else "")
        if err:
            if request.is_json:
                return jsonify({"error": err}), 400
            return render_template("submit.html", p=p, ollama_ok=llm_available(), error=err, code=code,
                                   method=method, model=model, lang=lang), 400
        sub = Submission(problem_id=pid, code=code, method=method, model=None if model == NO_AI else model, lang=lang,
                         source=d.get("source", "web"), subject=d.get("subject"))
        db.session.add(sub)
        db.session.flush()
        job = Job(submission_id=sub.id)
        db.session.add(job)
        db.session.commit()
        enqueue(app, job.id)
        if request.is_json:
            return jsonify({"job_id": job.id})
        return redirect(url_for("job_page", job_id=job.id))

    @app.get("/api/jobs/<int:job_id>")
    def api_job(job_id):
        job = db.session.get(Job, job_id) or abort(404, f"작업을 찾을 수 없습니다: {job_id}")
        if job.status == "done":
            res = json.loads(job.result_json)
            res["diag_type_ko"] = TYPE_KO.get(res.get("diag_type") or "", "")
            res["diag_rule_ko"] = TYPE_KO.get(res.get("diag_rule") or "", "")   # 실행 결과 규칙으로 확정된 유형
            return jsonify({"status": "done", "result": res})
        if job.status == "error":
            return jsonify({"status": "error", "message": job.error})
        sub = job.submission
        return jsonify({"status": job.status, "done": job.done, "total": job.total,
                        "stage": jobs.stage.get(job_id, "search"),
                        "ai_input": sub.method in LLM_METHODS,      # 진행 문구: AI가 입력을 만드는지
                        "ai_diag": sub.model is not None})          # 원인 진단에 AI를 쓰는지

    def _json_body() -> dict:
        """사용자 실험 API의 요청 본문. JSON 객체가 아니면 400 (500으로 터지지 않게)."""
        d = request.get_json(force=True, silent=True)
        if not isinstance(d, dict):
            abort(400, "요청 형식이 올바르지 않습니다.")
        return d

    def _session(d) -> StudySession:
        try:
            subject, order = d.get("subject"), int(d.get("order", 0))
        except (TypeError, ValueError):
            abort(400, "과제 번호가 올바르지 않습니다.")
        if not isinstance(subject, str):
            abort(400, "참가자 ID가 올바르지 않습니다.")
        tasks = _assignment(subject)
        if not (1 <= order <= len(tasks)):
            abort(400, "배정표에 없는 과제")
        s = StudySession.query.filter_by(subject=subject, task_order=order).first()
        if s is None:
            t = tasks[order - 1]
            s = StudySession(subject=subject, task_order=order, problem_id=t["problem"], bug_file=t["bug"],
                             condition=t["condition"])
            db.session.add(s)
        return s

    @app.post("/api/study/start")
    def api_study_start():
        s = _session(_json_body())
        if s.opened_at is None:             # 새로고침해도 처음 연 시각을 유지
            s.opened_at = now()
        db.session.commit()
        return jsonify({"ok": True, "opened_at": str(s.opened_at)})

    @app.post("/api/study/tool")
    def api_study_tool():
        s = _session(_json_body())
        if s.condition != "tool":
            abort(400, "이 과제는 도구를 쓸 수 없는 과제입니다.")
        s.used_tool_count = (s.used_tool_count or 0) + 1
        db.session.commit()
        return jsonify({"ok": True, "used_tool_count": s.used_tool_count})

    @app.post("/api/study/answer")
    def api_study_answer():
        d = _json_body()
        s = _session(d)
        if s.opened_at is None:              # 시작 기록이 없으면 걸린 시간을 잴 수 없다 (화면은 새로고침 후 다시 제출)
            abort(400, "과제 시작 기록이 없습니다. 새로고침한 뒤 다시 제출해 주세요.")
        if s.answered_at is None:
            s.answered_at = now()
            s.answer_text = str(d.get("answer") or "")
            s.gave_up = bool(d.get("gave_up", False))
        db.session.commit()
        return jsonify({"ok": True, "seconds": s.seconds})

    return app


def _assignment(subject: str) -> list[dict]:
    """배정표에서 피험자의 과제 목록 (order 순)."""
    if not subject or not os.path.isfile(ASSIGNMENT):
        return []
    with open(ASSIGNMENT, encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["subject"] == subject]
    return sorted(rows, key=lambda r: int(r["order"]))


if __name__ == "__main__":
    import logging

    from flask import cli
    # 내 PC에서만 여는 서버라 Flask·Werkzeug의 시작 안내("development server" 경고)와 요청 기록은 숨긴다. 오류는 그대로 보인다.
    cli.show_server_banner = lambda *args, **kwargs: None
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    print("\nWhyWrong 웹을 시작합니다: http://127.0.0.1:5000\n\n"
          "  - AI 방법은 Ollama가 켜져 있어야 합니다. 없으면 무작위·경계값 방법에서 AI 모델을 'AI 쓰지 않음'으로 고르세요.\n"
          "  - 끝내려면 이 창을 닫으세요.\n", flush=True)
    create_app().run(host="127.0.0.1", port=5000, debug=False, threaded=True)
