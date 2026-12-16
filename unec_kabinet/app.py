"""
Unec_Kabinet - web version of lab_project_pds.py

Every menu option of the original console program is a page here:

  Login (teacher / student, 3 password attempts, 30 second ban)
  Student panel: Digital journal, Class schedule, Exam results, Final results
  Teacher panel: Digital journal, Exam results, Register student, Remove student

Data lives in the data/ folder next to this file (student_data.json and
teacher_data.json). Set KABINET_DATA_DIR to use another folder.

Run locally:  pip install -r requirements.txt
              python app.py
Open:         http://127.0.0.1:5000
On Render:    gunicorn app:app   (see render.yaml)
"""
import datetime
import hashlib
import json
import os
import re
from functools import wraps
from pathlib import Path

from flask import (Flask, flash, redirect, render_template, request, session,
                   url_for)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("KABINET_DATA_DIR", BASE_DIR / "data"))
STUDENT_FILE = DATA_DIR / "student_data.json"
TEACHER_FILE = DATA_DIR / "teacher_data.json"

BAN_SECONDS = 30          # same as the console version
MAX_ATTEMPTS = 3          # same as the console version
ABSENCE_LIMIT = 7         # q/b above this means FAILED
PASS_LIMIT = 50           # total result at or below this means FAILED
EXAM_MAX = 80

SUBJECTS = ["Programming", "Information Security", "Mathematical Analysis",
            "History of Azerbaijan", "Civil Defence", "XDIAK"]

SUBJECT_ICONS = {
    "Programming": "💻",
    "Information Security": "🔐",
    "Mathematical Analysis": "∑",
    "History of Azerbaijan": "🏛️",
    "Civil Defence": "🛡️",
    "XDIAK": "📘",
}

SCHEDULE = [
    ("Monday", [("Civil Defence", "Lecture"), ("Programming", "Lecture"),
                ("Information Security", "Seminar")]),
    ("Tuesday", [("Mathematical Analysis", "Lecture"), ("History of Azerbaijan", "Seminar"),
                 ("Programming", "Lab")]),
    ("Wednesday", [("XDIAK", "Seminar"), ("Information Security", "Lecture"),
                   ("Civil Defence", "Seminar")]),
    ("Thursday", [("Mathematical Analysis", "Seminar"), ("Programming", "Lecture"),
                  ("History of Azerbaijan", "Lecture")]),
    ("Friday", [("Information Security", "Seminar"), ("XDIAK", "Seminar"),
                ("Mathematical Analysis", "Lecture")]),
]

app = Flask(__name__)
app.secret_key = os.environ.get("KABINET_SECRET", "change-me-unec-kabinet")


# --------------------------------------------------------------------------
# Data helpers (same as update_db in the console version)
# --------------------------------------------------------------------------
def load_db(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def update_db(db, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=4, ensure_ascii=False)


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def check_password(password):
    """Same 4 rules as check_password() in the console version.
    Returns (ok, list of (passed, rule_text))."""
    rules = [
        (bool(re.search(r"[a-z]", password)), "Add at least one Lowercase Letter"),
        (bool(re.search(r"[A-Z]", password)), "Add at least one Uppercase Letter"),
        (bool(re.search(r"[0-9]", password)), "Add at least one Number"),
        (len(password) >= 8, "Password must be at least 8 characters"),
    ]
    return all(ok for ok, _ in rules), rules


def new_student_record(name, surname, hashed):
    """Same structure registration() writes in the console version."""
    return {
        "student_name": name,
        "student_surname": surname,
        "password": hashed,
        "ban": {"condition": False, "start": 0},
        "journal": {"subjects": {s: {"q/b": 0, "i/e": 0, "mark": []} for s in SUBJECTS}},
        "exam_results": {s: 0 for s in SUBJECTS},
        "subjects": {"Programming": 6, "Information Security": 6, "Mathematical Analysis": 6,
                     "History of Azerbaijan": 5, "Civil Defence": 3, "XDIAK": 4},
    }


# --------------------------------------------------------------------------
# Student logic (the Student class from the console version)
# --------------------------------------------------------------------------
class Student:
    def __init__(self, mail, db):
        self.mail = mail
        self.db = db
        self.name = db[mail]["student_name"]
        self.surname = db[mail]["student_surname"]

    def journal(self, subject):
        j = self.db[self.mail]["journal"]["subjects"][subject]
        return {
            "subject": subject,
            "qb": j["q/b"],
            "ie": j["i/e"],
            "marks": [int(m) for m in j["mark"]],
            "failed": j["q/b"] > ABSENCE_LIMIT,
        }

    def exam_results(self):
        return self.db[self.mail]["exam_results"]

    def final_result(self, subject):
        marks_ln = self.db[self.mail]["journal"]["subjects"][subject]["mark"]
        marks_sum = sum(map(int, marks_ln))
        n = len(marks_ln)
        # Console version wrote `if l:=len(marks_ln)>=4`, which sets l to True (1)
        # instead of the number of marks. Here the average uses the real count.
        if n >= 4:
            journal_points = int(marks_sum / n) * 2 + 1
        else:
            journal_points = int(marks_sum / 4)
        exam = self.db[self.mail]["exam_results"][subject]
        total = journal_points + exam
        return {
            "subject": subject,
            "journal_points": journal_points,
            "exam": exam,
            "total": total,
            "failed": total <= PASS_LIMIT,
            "absence_failed": self.db[self.mail]["journal"]["subjects"][subject]["q/b"] > ABSENCE_LIMIT,
        }


# --------------------------------------------------------------------------
# Login, attempts and bans
# --------------------------------------------------------------------------
def ban_remaining(record):
    """Seconds of ban left, or 0. Clears an expired ban like the console version."""
    ban = record.get("ban", {})
    if not ban.get("condition"):
        return 0
    try:
        start = datetime.datetime.fromisoformat(ban["start"])
    except (TypeError, ValueError):
        return 0
    left = BAN_SECONDS - (datetime.datetime.now() - start).total_seconds()
    return max(0, int(left) + 1) if left > 0 else 0


def ban_user(db, mail, path):
    db[mail]["ban"]["condition"] = True
    db[mail]["ban"]["start"] = datetime.datetime.now().isoformat()
    update_db(db, path)


def login_required(role):
    def deco(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if session.get("role") != role or not session.get("mail"):
                flash("Please log in first.", "error")
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapper
    return deco


@app.route("/", methods=["GET", "POST"])
def login():
    role = request.values.get("role", "student")
    if request.method == "POST":
        mail = request.form.get("mail", "").strip()
        password = request.form.get("password", "").strip()
        is_teacher = role == "teacher"
        path = TEACHER_FILE if is_teacher else STUDENT_FILE
        db = load_db(path)

        if not re.match(r"^[\w.]+@\w+\.[a-z]+$", mail):
            flash("Invalid mail address.", "error")
            return render_template("login.html", role=role, mail=mail)
        if mail not in db:
            flash("There is no such mail address. Try again.", "error")
            return render_template("login.html", role=role, mail=mail)

        left = ban_remaining(db[mail])
        if left:
            flash(f"You are banned. Try again in {left} seconds.", "error")
            return render_template("login.html", role=role, mail=mail, ban_left=left)
        if db[mail]["ban"]["condition"]:          # ban expired: clear it
            db[mail]["ban"]["condition"] = False
            db[mail]["ban"]["start"] = 0
            update_db(db, path)

        attempts = session.setdefault("attempts", {})
        key = f"{role}:{mail}"
        if hash_password(password) == db[mail]["password"]:
            attempts.pop(key, None)
            session["attempts"] = attempts
            session["role"] = role
            session["mail"] = mail
            return redirect(url_for("teacher_home" if is_teacher else "student_home"))

        attempts[key] = attempts.get(key, 0) + 1
        session["attempts"] = attempts
        remaining = MAX_ATTEMPTS - attempts[key]
        if remaining <= 0:
            attempts.pop(key, None)
            session["attempts"] = attempts
            ban_user(db, mail, path)
            flash(f"0 attempts left, you are banned for {BAN_SECONDS} seconds.", "error")
            return render_template("login.html", role=role, mail=mail, ban_left=BAN_SECONDS)
        flash(f"Invalid password. You have {remaining} attempt{'s' if remaining != 1 else ''} left.", "error")
        return render_template("login.html", role=role, mail=mail)

    return render_template("login.html", role=role, mail="")


@app.route("/logout")
def logout():
    session.pop("role", None)
    session.pop("mail", None)
    flash("You have been logged out.", "ok")
    return redirect(url_for("login"))


# --------------------------------------------------------------------------
# Student panel
# --------------------------------------------------------------------------
def current_student():
    db = load_db(STUDENT_FILE)
    if session["mail"] not in db:          # removed by a teacher meanwhile
        return None
    return Student(session["mail"], db)


@app.route("/student")
@login_required("student")
def student_home():
    st = current_student()
    if not st:
        return redirect(url_for("logout"))
    journals = [st.journal(s) for s in SUBJECTS]
    finals = [st.final_result(s) for s in SUBJECTS]
    all_marks = [m for j in journals for m in j["marks"]]
    stats = {
        "avg_mark": round(sum(all_marks) / len(all_marks), 1) if all_marks else 0,
        "attended": sum(j["ie"] for j in journals),
        "absent": sum(j["qb"] for j in journals),
        "passed": sum(1 for f in finals if not f["failed"]),
    }
    today = datetime.datetime.now().strftime("%A")
    today_classes = dict(SCHEDULE).get(today, [])
    return render_template("student_home.html", st=st, journals=journals, finals=finals,
                           stats=stats, today=today, today_classes=today_classes,
                           icons=SUBJECT_ICONS, active="home")


@app.route("/student/journal")
@login_required("student")
def student_journal():
    st = current_student()
    if not st:
        return redirect(url_for("logout"))
    subject = request.args.get("subject", SUBJECTS[0])
    if subject not in SUBJECTS:
        flash("Invalid choice.", "error")
        subject = SUBJECTS[0]
    return render_template("student_journal.html", st=st, subjects=SUBJECTS, subject=subject,
                           j=st.journal(subject), limit=ABSENCE_LIMIT,
                           icons=SUBJECT_ICONS, active="journal")


@app.route("/student/schedule")
@login_required("student")
def student_schedule():
    st = current_student()
    if not st:
        return redirect(url_for("logout"))
    today = datetime.datetime.now().strftime("%A")
    return render_template("student_schedule.html", st=st, schedule=SCHEDULE, today=today,
                           icons=SUBJECT_ICONS, active="schedule")


@app.route("/student/exams")
@login_required("student")
def student_exams():
    st = current_student()
    if not st:
        return redirect(url_for("logout"))
    return render_template("student_exams.html", st=st, results=st.exam_results(),
                           exam_max=EXAM_MAX, icons=SUBJECT_ICONS, active="exams")


@app.route("/student/final")
@login_required("student")
def student_final():
    st = current_student()
    if not st:
        return redirect(url_for("logout"))
    subject = request.args.get("subject", SUBJECTS[0])
    if subject not in SUBJECTS:
        flash("Invalid choice.", "error")
        subject = SUBJECTS[0]
    return render_template("student_final.html", st=st, subjects=SUBJECTS, subject=subject,
                           f=st.final_result(subject), pass_limit=PASS_LIMIT,
                           icons=SUBJECT_ICONS, active="final")


# --------------------------------------------------------------------------
# Teacher panel
# --------------------------------------------------------------------------
def teacher_ctx():
    tdb = load_db(TEACHER_FILE)
    mail = session["mail"]
    return {"t_mail": mail, "t_subject": tdb[mail]["subject"]}


def student_rows(sdb, subject):
    rows = []
    for mail, rec in sdb.items():
        j = rec["journal"]["subjects"][subject]
        rows.append({
            "mail": mail,
            "name": f'{rec["student_name"]} {rec["student_surname"]}',
            "qb": j["q/b"], "ie": j["i/e"], "marks": j["mark"],
            "exam": rec["exam_results"][subject],
            "failed": j["q/b"] > ABSENCE_LIMIT,
        })
    return sorted(rows, key=lambda r: r["name"])


@app.route("/teacher")
@login_required("teacher")
def teacher_home():
    ctx = teacher_ctx()
    sdb = load_db(STUDENT_FILE)
    rows = student_rows(sdb, ctx["t_subject"])
    marks = [int(m) for r in rows for m in r["marks"]]
    stats = {
        "students": len(rows),
        "avg_mark": round(sum(marks) / len(marks), 1) if marks else 0,
        "avg_exam": round(sum(r["exam"] for r in rows) / len(rows), 1) if rows else 0,
        "at_risk": sum(1 for r in rows if r["failed"]),
    }
    return render_template("teacher_home.html", rows=rows, stats=stats,
                           limit=ABSENCE_LIMIT, active="home", **ctx)


@app.route("/teacher/journal", methods=["GET", "POST"])
@login_required("teacher")
def teacher_journal():
    ctx = teacher_ctx()
    subject = ctx["t_subject"]
    sdb = load_db(STUDENT_FILE)
    if request.method == "POST":
        email = request.form.get("mail", "").strip()
        presence = request.form.get("presence")
        mark = request.form.get("mark", "").strip()
        if email not in sdb:
            flash("This email doesn't exist.", "error")
        elif presence not in ("y", "n"):
            flash("Invalid presence.", "error")
        elif presence == "y" and mark and mark not in [str(i) for i in range(11)]:
            flash("Invalid mark. Use a number from 0 to 10.", "error")
        else:
            j = sdb[email]["journal"]["subjects"][subject]
            if presence == "y":
                j["i/e"] += 1
                if mark:
                    j["mark"].append(mark)
            else:
                j["q/b"] += 1
            update_db(sdb, STUDENT_FILE)
            name = f'{sdb[email]["student_name"]} {sdb[email]["student_surname"]}'
            what = "present" + (f", mark {mark}" if presence == "y" and mark else "") if presence == "y" else "absent"
            flash(f"Saved: {name} marked {what}. Now i/e {j['i/e']}, q/b {j['q/b']}, "
                  f"marks {' '.join(j['mark']) or 'none'}.", "ok")
        return redirect(url_for("teacher_journal", q=request.form.get("q", "")))
    q = request.args.get("q", "").strip().lower()
    rows = [r for r in student_rows(sdb, subject)
            if not q or q in r["mail"].lower() or q in r["name"].lower()]
    return render_template("teacher_journal.html", rows=rows, q=q, limit=ABSENCE_LIMIT,
                           active="journal", **ctx)


@app.route("/teacher/exams", methods=["GET", "POST"])
@login_required("teacher")
def teacher_exams():
    ctx = teacher_ctx()
    subject = ctx["t_subject"]
    sdb = load_db(STUDENT_FILE)
    if request.method == "POST":
        email = request.form.get("mail", "").strip()
        raw = request.form.get("result", "").strip()
        if email not in sdb:
            flash("This email doesn't exist.", "error")
        else:
            try:
                result = int(raw)
            except ValueError:
                flash("Please enter a number.", "error")
                return redirect(url_for("teacher_exams"))
            if result < 0 or result > EXAM_MAX:
                flash(f"Please enter a value between 0 and {EXAM_MAX}.", "error")
            else:
                sdb[email]["exam_results"][subject] = result
                update_db(sdb, STUDENT_FILE)
                flash(f"Exam result saved: {email} got {result} in {subject}.", "ok")
        return redirect(url_for("teacher_exams"))
    return render_template("teacher_exams.html", rows=student_rows(sdb, subject),
                           exam_max=EXAM_MAX, active="exams", **ctx)


@app.route("/teacher/register", methods=["GET", "POST"])
@login_required("teacher")
def teacher_register():
    ctx = teacher_ctx()
    form = {"name": "", "surname": "", "email": ""}
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in form}
        password = request.form.get("password", "").strip()
        sdb = load_db(STUDENT_FILE)
        ok, rules = check_password(password)
        if not form["name"] or not form["surname"]:
            flash("Please enter the student's name and surname.", "error")
        elif not re.match(r"^[\w.-]+@gmail\.com$", form["email"]):
            flash("Invalid input: the email must be a @gmail.com address.", "error")
        elif form["email"] in sdb:
            flash("This email already taken.", "error")
        elif not ok:
            missing = ", ".join(text for passed, text in rules if not passed)
            flash(f"Password is too weak: {missing}.", "error")
        else:
            sdb[form["email"]] = new_student_record(form["name"], form["surname"],
                                                    hash_password(password))
            update_db(sdb, STUDENT_FILE)
            flash(f"Success! {form['name']} {form['surname']} is registered.", "ok")
            return redirect(url_for("teacher_register"))
    return render_template("teacher_register.html", form=form, active="register", **ctx)


@app.route("/teacher/remove", methods=["GET", "POST"])
@login_required("teacher")
def teacher_remove():
    ctx = teacher_ctx()
    sdb = load_db(STUDENT_FILE)
    if request.method == "POST":
        email = request.form.get("mail", "").strip()
        if email not in sdb:
            flash("This email doesn't exist.", "error")
        elif request.form.get("sure") != "y":
            flash("Removal cancelled.", "ok")
        else:
            del sdb[email]
            update_db(sdb, STUDENT_FILE)
            flash(f"Student {email} removed successfully!", "ok")
        return redirect(url_for("teacher_remove"))
    return render_template("teacher_remove.html", rows=student_rows(sdb, ctx["t_subject"]),
                           active="remove", **ctx)


@app.context_processor
def inject_globals():
    return {"year": datetime.date.today().year}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
