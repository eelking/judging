import os
import secrets
import string
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

database_url = os.environ.get("DATABASE_URL", "sqlite:///judging.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}

db = SQLAlchemy(app)


class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    password_hash = db.Column(db.String(255), nullable=False)


class Settings(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    submissions_open = db.Column(db.Boolean, default=True, nullable=False)
    current_team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=True)


class Judge(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    pin_hash = db.Column(db.String(255), nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)


class Team(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    number = db.Column(db.String(30), nullable=False, unique=True)
    name = db.Column(db.String(120), nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)


class Score(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    judge_id = db.Column(db.Integer, db.ForeignKey("judge.id"), nullable=False)
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=False)
    score1 = db.Column(db.Float, nullable=False)
    score2 = db.Column(db.Float, nullable=False)
    submitted = db.Column(db.Boolean, default=True, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint("judge_id", "team_id", name="uq_judge_team"),)

    @property
    def total(self):
        return self.score1 + self.score2


def random_pin(length=6):
    return "".join(secrets.choice(string.digits) for _ in range(length))


def get_settings():
    settings = db.session.get(Settings, 1)
    if settings is None:
        settings = Settings(id=1, submissions_open=True)
        db.session.add(settings)
        db.session.commit()
    return settings


def active_judges():
    return Judge.query.filter_by(active=True).order_by(Judge.id).all()


def rounded_trimmed_average(values):
    if len(values) < 3:
        return None

    import math

    middle = sorted(values)[1:-1]
    avg = sum(middle) / len(middle)

    return math.floor(avg * 100 + 0.5) / 100


def team_score_summary(team_id):
    judges = active_judges()
    total_judges = len(judges)

    rows = Score.query.filter_by(
        team_id=team_id,
        submitted=True
    ).all()

    by_judge = {row.judge_id: row for row in rows}

    # 모든 심사위원이 제출했는지 확인
    missing_judges = [
        judge for judge in judges
        if judge.id not in by_judge
    ]

    submitted = total_judges - len(missing_judges)

    if missing_judges:
        return None, None, None, submitted, total_judges

    # 모든 심사위원의 점수를 가져옴
    scores1 = [by_judge[judge.id].score1 for judge in judges]
    scores2 = [by_judge[judge.id].score2 for judge in judges]


    if total_judges < 3:
            avg1 = sum(scores1) // total_judges
            avg2 = sum(scores2) // total_judges
            return avg1, avg2, avg1 + avg2, submitted, total_judges

    avg1 = rounded_trimmed_average(scores1)
    avg2 = rounded_trimmed_average(scores2)

    if avg1 is None or avg2 is None:
        return None, None, None, submitted, total_judges

    total = avg1 + avg2

    return avg1, avg2, total, submitted, total_judges


def team_average(team_id):
    avg1, avg2, total, submitted, count = (
        team_score_summary(team_id)
    )
    return total, submitted, count


def login_required(role):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if session.get("role") != role:
                return redirect(url_for("admin_login" if role == "admin" else "judge_login"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


@app.context_processor
def inject_settings():
    return {"site_settings": get_settings()}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        account = Admin.query.first()
        password = request.form.get("password", "")
        if account and check_password_hash(account.password_hash, password):
            session.clear()
            session["role"] = "admin"
            return redirect(url_for("admin_dashboard"))
        flash("관리자 비밀번호가 올바르지 않습니다.", "error")
    return render_template("admin_login.html")


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/judge/login", methods=["GET", "POST"])
def judge_login():
    if request.method == "POST":
        pin = request.form.get("pin", "").strip()
        for judge in active_judges():
            if check_password_hash(judge.pin_hash, pin):
                session.clear()
                session["role"] = "judge"
                session["judge_id"] = judge.id
                return redirect(url_for("judge_page"))
        flash("PIN이 올바르지 않습니다.", "error")
    return render_template("judge_login.html")


@app.route("/judge/logout")
def judge_logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/judge", methods=["GET", "POST"])
@login_required("judge")
def judge_page():
    judge = db.session.get(Judge, session["judge_id"])
    if not judge or not judge.active:
        session.clear()
        return redirect(url_for("judge_login"))

    settings = get_settings()
    team = db.session.get(Team, settings.current_team_id) if settings.current_team_id else None
    score = Score.query.filter_by(judge_id=judge.id, team_id=team.id).first() if team else None

    if request.method == "POST":
        if not team:
            flash("현재 지정된 팀이 없습니다.", "error")
            return redirect(url_for("judge_page"))
        if not settings.submissions_open:
            flash("관리자가 점수 제출을 마감했습니다.", "error")
            return redirect(url_for("judge_page"))
        try:
            values = [
                float(request.form.get("score1", "")),
                float(request.form.get("score2", ""))
            ]
            if any(v < 0 for v in values):
                raise ValueError
        except (ValueError, TypeError):
            flash("각 점수는 0점 이상의 숫자로 입력해 주세요.", "error")
            return redirect(url_for("judge_page"))

        if score is None:
            score = Score(judge_id=judge.id, team_id=team.id)
            db.session.add(score)
        score.score1 = values[0]
        score.score2 = values[1]
        score.submitted = True
        db.session.commit()
        flash("점수가 제출되었습니다. 마감 전까지 수정할 수 있습니다.", "success")
        return redirect(url_for("judge_page"))

    return render_template("judge.html", judge=judge, team=team, score=score)


@app.route("/admin", methods=["GET", "POST"])
@login_required("admin")
def admin_dashboard():
    settings = get_settings()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "add_team":
            number = request.form.get("number", "").strip()
            name = request.form.get("name", "").strip()
            if number and name:
                if Team.query.filter_by(number=number).first():
                    flash("이미 사용 중인 팀 번호입니다.", "error")
                else:
                    max_order = db.session.query(func.max(Team.sort_order)).scalar() or 0
                    team = Team(number=number, name=name, sort_order=max_order + 1)
                    db.session.add(team)
                    db.session.commit()
                    if not settings.current_team_id:
                        settings.current_team_id = team.id
                        db.session.commit()
                    flash("팀이 추가되었습니다.", "success")

        elif action == "add_judge":
            name = request.form.get("name", "").strip()
            if name:
                pin = random_pin()
                db.session.add(Judge(name=name, pin_hash=generate_password_hash(pin)))
                db.session.commit()
                flash(f"{name}의 새 PIN: {pin} (지금 따로 저장해 주세요.)", "success")

        elif action == "toggle_submission":
            settings.submissions_open = not settings.submissions_open
            db.session.commit()
            flash("점수 제출 상태가 변경되었습니다.", "success")

        elif action in ("next_team", "previous_team"):
            teams = Team.query.order_by(Team.sort_order, Team.id).all()
            if not teams:
                flash("먼저 팀을 등록해 주세요.", "error")
            else:
                current_index = next((i for i, a in enumerate(teams)
                                      if a.id == settings.current_team_id), -1)
                target_index = current_index + (1 if action == "next_team" else -1)
                if action == "next_team" and current_index >= 0:
                    current = teams[current_index]
                    average, submitted, total = team_average(current.id)
                    if submitted != total:
                        flash(f"다음 팀으로 넘어갈 수 없습니다. 제출 완료: {submitted}/{total}명", "error")
                        return redirect(url_for("admin_dashboard"))
                if 0 <= target_index < len(teams):
                    settings.current_team_id = teams[target_index].id
                    db.session.commit()
                    flash("현재 팀이 변경되었습니다.", "success")
                else:
                    flash("이동할 팀이 없습니다.", "error")

        elif action == "set_judge_count":
            try:
                desired = int(request.form.get("judge_count", "6"))
                if desired < 1 or desired > 30:
                    raise ValueError
                current = active_judges()
                if desired > len(current):
                    created_pins = []
                    for i in range(len(current) + 1, desired + 1):
                        pin = random_pin()
                        db.session.add(Judge(name=f"심사위원 {i}", pin_hash=generate_password_hash(pin)))
                        created_pins.append(f"심사위원 {i}: {pin}")
                    db.session.commit()
                    flash("추가된 심사위원 PIN: " + " / ".join(created_pins), "success")
                elif desired < len(current):
                    # Do not silently remove judges with existing scores.
                    to_remove = current[desired:]
                    if any(Score.query.filter_by(judge_id=j.id).first() for j in to_remove):
                        flash("이미 점수를 제출한 심사위원이 있어 인원수를 줄일 수 없습니다.", "error")
                    else:
                        for j in to_remove:
                            j.active = False
                        db.session.commit()
                        flash("심사위원 수가 변경되었습니다.", "success")
            except ValueError:
                flash("심사위원 수는 1명에서 30명 사이로 입력해 주세요.", "error")

        elif action == "delete_team":
            team_id = request.form.get("team_id", type=int)
            team = db.session.get(Team, team_id)

            if team:
                try:
                    # 현재 심사 중인 팀 초기화
                    if settings.current_team_id == team.id:
                        settings.current_team_id = None

                    # 팀에 등록된 점수 삭제
                    Score.query.filter_by(team_id=team.id).delete(
                        synchronize_session=False
                    )

                    # 팀 삭제
                    db.session.delete(team)

                    db.session.commit()

                    flash("팀이 삭제되었습니다.", "success")

                except Exception as e:
                    db.session.rollback()
                    print("팀 삭제 오류:", e)
                    flash("팀 삭제 중 오류가 발생했습니다.", "error")

            else:
                flash("삭제할 팀을 찾을 수 없습니다.", "error")
        return redirect(url_for("admin_dashboard"))

    teams = Team.query.order_by(Team.sort_order, Team.id).all()
    judges = active_judges()
    current = db.session.get(Team, settings.current_team_id) if settings.current_team_id else None
    progress = None
    if current:
        _, submitted, total = team_average(current.id)
        progress = (submitted, total)
    return render_template("admin.html", settings=settings, teams=teams,
                           judges=judges, current=current, progress=progress)


@app.route("/scoreboard")
def scoreboard():
    settings = get_settings()
    view = request.args.get("view", "judge")
    team = db.session.get(Team, settings.current_team_id) if settings.current_team_id else None
    judges = active_judges()
    rows = []
    average = None
    avg1 = None
    avg2 = None
    submitted = 0
    total_judges = len(judges)

    if team:
        scores = {s.judge_id: s for s in Score.query.filter_by(team_id=team.id, submitted=True).all()}
        for judge in judges:
            score = scores.get(judge.id)
            rows.append({"judge": judge, "score": score})
        avg1, avg2, average, submitted, total_judges = (
            team_score_summary(team.id)
        )

    ranking = []
    for a in Team.query.order_by(Team.sort_order, Team.id).all():
        avg, count, total = team_average(a.id)
        if avg is not None:
            ranking.append({"team": a, "average": avg})
    ranking.sort(key=lambda item: (-item["average"], item["team"].sort_order, item["team"].id))

    return render_template("scoreboard.html", view=view, team=team, rows=rows,
                           average=average, avg1=avg1, avg2=avg2, submitted=submitted, total_judges=total_judges,
                           ranking=ranking)


@app.route("/setup-info")
def setup_info():
    return render_template("setup_info.html")


with app.app_context():
    db.create_all()
    if Admin.query.first() is None:
        initial_password = os.environ.get("ADMIN_PASSWORD") or secrets.token_urlsafe(10)
        db.session.add(Admin(password_hash=generate_password_hash(initial_password)))
        db.session.commit()
        print("\\n=== JUDGING SYSTEM INITIAL ADMIN PASSWORD ===")
        print(initial_password)
        print("Save this password. It is not shown again. Set ADMIN_PASSWORD to choose your own.")
        print("=============================================\\n")
    if Settings.query.first() is None:
        db.session.add(Settings(id=1, submissions_open=True))
        db.session.commit()
    if Judge.query.count() == 0:
        initial_pins = []
        for i in range(1, 8):
            pin = random_pin()
            db.session.add(Judge(name=f"심사위원 {i}", pin_hash=generate_password_hash(pin)))
            initial_pins.append(f"심사위원 {i}: {pin}")
        db.session.commit()
        print("\\n=== INITIAL JUDGE PINS ===")
        print("\\n".join(initial_pins))
        print("Save these PINs. New PINs can be created in the admin page.")
        print("==========================\\n")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
