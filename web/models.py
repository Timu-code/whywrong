"""DB 테이블 (SQLAlchemy). 기본은 SQLite 파일 instance/whywrong.db, 환경 변수 WHYWRONG_DB_URL로 PostgreSQL 전환 가능."""
from __future__ import annotations

import datetime as dt

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def now():
    return dt.datetime.now()


def add_missing_columns() -> None:
    """create_all()은 이미 있는 테이블에 열을 추가하지 않으므로, 나중에 생긴 열을 직접 추가한다."""
    cols = {c["name"] for c in db.inspect(db.engine).get_columns("submission")}
    if "lang" not in cols:
        with db.engine.begin() as conn:
            conn.execute(db.text("ALTER TABLE submission ADD COLUMN lang VARCHAR(16) DEFAULT 'python'"))


class Submission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    problem_id = db.Column(db.String(16), nullable=False)
    code = db.Column(db.Text, nullable=False)
    method = db.Column(db.String(16), nullable=False)
    model = db.Column(db.String(64))
    lang = db.Column(db.String(16), default="python")       # runner.LANGS 키
    source = db.Column(db.String(16), default="web")       # web | study
    subject = db.Column(db.String(32))                       # 사용자 실험에서 온 제출이면 피험자 ID
    created_at = db.Column(db.DateTime, default=now)
    job = db.relationship("Job", backref="submission", uselist=False)


class Job(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey("submission.id"), nullable=False)
    status = db.Column(db.String(16), default="queued")     # queued | running | done | error
    done = db.Column(db.Integer, default=0)
    total = db.Column(db.Integer, default=0)
    result_json = db.Column(db.Text)
    error = db.Column(db.Text)
    started_at = db.Column(db.DateTime)
    finished_at = db.Column(db.DateTime)


class StudySession(db.Model):
    """사용자 실험: 피험자 × 과제 하나. 화면이 열린 시각과 답한 시각을 서버가 기록한다."""
    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(32), nullable=False)
    task_order = db.Column(db.Integer, nullable=False)
    problem_id = db.Column(db.String(16), nullable=False)
    bug_file = db.Column(db.String(64), nullable=False)
    condition = db.Column(db.String(8), nullable=False)     # tool | none
    opened_at = db.Column(db.DateTime)
    answered_at = db.Column(db.DateTime)
    answer_text = db.Column(db.Text)
    gave_up = db.Column(db.Boolean, default=False)
    used_tool_count = db.Column(db.Integer, default=0)
    __table_args__ = (db.UniqueConstraint("subject", "task_order"),)

    @property
    def seconds(self):
        if self.opened_at and self.answered_at:
            return round((self.answered_at - self.opened_at).total_seconds(), 1)
        return None
