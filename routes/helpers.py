import os
import uuid
from functools import wraps

from flask import abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from forms import EmptyForm
from models import Attendance, Examination, Result, Teacher, Timetable
from models.academic import DAYS


def role_required(*roles):
    """Allow only signed-in users with one of the given roles."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def current_teacher():
    return Teacher.query.filter_by(user_id=current_user.id).first()


def table_page(title, headers, rows, **options):
    """One reusable list page. rows = [(cells, actions)], actions = [(label, url, style, method)]."""
    return render_template("shared/table.html", title=title, headers=headers, rows=rows,
                           action_form=EmptyForm(), **options)


def form_page(title, form, back):
    return render_template("shared/form.html", title=title, form=form, back=back)


def matches(query, *values):
    return not query or any(query.lower() in str(v).lower() for v in values)


def check_post():
    """Validate the CSRF token of a button form."""
    if not EmptyForm().validate_on_submit():
        abort(400)


def done(message, endpoint, category="success", **values):
    flash(message, category)
    return redirect(url_for(endpoint, **values))


def save_and_go(message, endpoint, **values):
    db.session.commit()
    return done(message, endpoint, **values)


def save_image(file):
    """Save an uploaded picture after checking its real content. Returns the new name or None."""
    if not file or not getattr(file, "filename", ""):
        return None
    head = file.stream.read(12)
    file.stream.seek(0)
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        ext = "png"
    elif head.startswith(b"\xff\xd8\xff"):
        ext = "jpg"
    elif head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        ext = "webp"
    else:
        return None
    name = f"{uuid.uuid4().hex}.{ext}"
    os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
    file.save(os.path.join(current_app.config["UPLOAD_FOLDER"], name))
    return name


def remove_image(name):
    if name:
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], os.path.basename(name))
        if os.path.exists(path):
            os.remove(path)


def grade(percent):
    for limit, letter in ((90, "A+"), (80, "A"), (70, "B+"), (60, "B"), (50, "C"), (35, "D")):
        if percent >= limit:
            return letter
    return "F"


# ---- Pages shared by the student and parent dashboards -------------------------------

def attendance_summary(student):
    records = Attendance.query.filter_by(student_id=student.id).order_by(Attendance.date.desc()).all()
    attended = sum(r.status in ("Present", "Late") for r in records)
    percent = round(attended * 100 / len(records), 1) if records else None
    return records, percent


def published_results(student):
    """Results grouped by exam. Only published exams are ever shown to families."""
    groups = []
    for exam in Examination.query.filter_by(published=True).order_by(Examination.exam_date).all():
        results = Result.query.filter_by(exam_id=exam.id, student_id=student.id).all()
        if results:
            total = sum(r.marks for r in results)
            maximum = exam.max_marks * len(results)
            percent = round(total * 100 / maximum, 1)
            groups.append({"exam": exam, "results": results, "total": total, "maximum": maximum,
                           "percent": percent, "grade": grade(percent)})
    return groups


def timetable_rows(**filters):
    rows = Timetable.query.filter_by(**filters).all()
    return sorted(rows, key=lambda r: (r.day, r.period))


def student_page(student, page, base_url):
    """Render profile / attendance / results / timetable for one student."""
    if page == "profile":
        return render_template("shared/profile.html", student=student)
    if page == "attendance":
        records, percent = attendance_summary(student)
        return render_template("shared/attendance.html", student=student, records=records, percent=percent)
    if page == "results":
        return render_template("shared/results.html", student=student, groups=published_results(student),
                               grade=grade)
    if page == "timetable":
        return render_template("shared/timetable.html", title=f"Timetable: {student.section.label}",
                               rows=timetable_rows(section_id=student.section_id), days=DAYS)
    abort(404)
