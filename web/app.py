"""WhyWrong 웹 서버 (Flask + SQLite).

실행:  python -m web.app   →  http://127.0.0.1:5000
화면(templates/, static/)은 조원 C가 꾸미고, 이 파일·models.py·jobs.py는 리더가 관리한다.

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
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from flask import Flask, Response, abort, jsonify, redirect, render_template, request, url_for  # noqa: E402

from src.pipeline import LLM_METHODS, TYPE_KO  # noqa: E402
from src.problem import list_problems, load_problem  # noqa: E402

from .jobs import enqueue  # noqa: E402
from .models import Job, StudySession, Submission, db, now  # noqa: E402

STUDY_KIT = os.path.join(ROOT, "docs", "user_study_kit")
ASSIGNMENT = os.path.join(STUDY_KIT, "assignment.csv")
METHODS = ["hybrid", "llm_random", "random", "edge", "llm"]
MODELS = ["qwen2.5-coder:1.5b", "qwen2.5-coder:3b", "qwen2.5-coder:7b"]
STUDY_METHOD, STUDY_MODEL = "hybrid", "qwen2.5-coder:1.5b"   # 사용자 실험에서 쓰는 설정 (빠른 응답 우선)


def create_app(db_url: str | None = None) -> Flask:
    app = Flask(__name__, instance_path=os.path.join(ROOT, "instance"))
    os.makedirs(app.instance_path, exist_ok=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = db_url or os.environ.get(
        "WHYWRONG_DB_URL", "sqlite:///" + os.path.join(app.instance_path, "whywrong.db"))
    app.config["JSON_AS_ASCII"] = False
    db.init_app(app)
    with app.app_context():
        db.create_all()

    @app.context_processor
    def _globals():
        return {"TYPE_KO": TYPE_KO, "METHODS": METHODS, "MODELS": MODELS}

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
        return render_template("submit.html", p=p)

    @app.get("/jobs/<int:job_id>")
    def job_page(job_id):
        job = db.session.get(Job, job_id) or abort(404)
        return render_template("job.html", job=job, sub=job.submission)

    @app.get("/history")
    def history():
        subs = Submission.query.order_by(Submission.id.desc()).limit(200).all()
        rows = []
        for s in subs:
            res = json.loads(s.job.result_json) if s.job and s.job.result_json else {}
            rows.append({"s": s, "job": s.job, "found": res.get("found"), "fail": res.get("fail_status"),
                         "type": res.get("diag_type")})
        return render_template("history.html", rows=rows)

    @app.get("/study/<subject>/<int:order>")
    def study_page(subject, order):
        tasks = _assignment(subject)
        if not tasks:
            abort(404, f"배정표에 피험자 {subject}가 없습니다: {ASSIGNMENT}")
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

    # ------------------------------------------------------------------ API
    @app.get("/api/problems")
    def api_problems():
        return jsonify([{"id": i, "title": t} for i, t in list_problems()])

    @app.post("/api/submit")
    def api_submit():
        d = request.get_json(force=True, silent=True) or request.form
        pid, code = d.get("problem_id", ""), d.get("code", "")
        method = d.get("method", "hybrid")
        model = d.get("model") or None
        if not code.strip():
            return jsonify({"error": "코드가 비어 있습니다."}), 400
        if method not in METHODS:
            return jsonify({"error": f"지원하지 않는 방법: {method}"}), 400
        try:
            load_problem(pid)
        except KeyError:
            return jsonify({"error": f"문제를 찾을 수 없음: {pid}"}), 404
        sub = Submission(problem_id=pid, code=code, method=method, model=model if method in LLM_METHODS else None,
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
        job = db.session.get(Job, job_id) or abort(404)
        if job.status == "done":
            res = json.loads(job.result_json)
            res["diag_type_ko"] = TYPE_KO.get(res.get("diag_type") or "", "")
            return jsonify({"status": "done", "result": res})
        if job.status == "error":
            return jsonify({"status": "error", "message": job.error})
        return jsonify({"status": job.status, "done": job.done, "total": job.total})

    def _session(d) -> StudySession:
        subject, order = d.get("subject"), int(d.get("order", 0))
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
        s = _session(request.get_json(force=True))
        if s.opened_at is None:             # 새로고침해도 처음 연 시각을 유지
            s.opened_at = now()
        db.session.commit()
        return jsonify({"ok": True, "opened_at": str(s.opened_at)})

    @app.post("/api/study/tool")
    def api_study_tool():
        s = _session(request.get_json(force=True))
        s.used_tool_count = (s.used_tool_count or 0) + 1
        db.session.commit()
        return jsonify({"ok": True, "used_tool_count": s.used_tool_count})

    @app.post("/api/study/answer")
    def api_study_answer():
        d = request.get_json(force=True)
        s = _session(d)
        if s.answered_at is None:
            s.answered_at = now()
            s.answer_text = d.get("answer", "")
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
    create_app().run(host="127.0.0.1", port=5000, debug=False, threaded=True)
