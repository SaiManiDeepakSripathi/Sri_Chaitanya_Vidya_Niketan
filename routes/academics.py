"""Attendance and marks entry, shared by admin and teachers, with permission checks."""
from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from extensions import db
from models import Attendance, Examination, Result, Section, Student, Subject, TeachingAssignment
from routes.helpers import check_post, current_teacher, role_required
from forms import EmptyForm

bp = Blueprint("academics", __name__, url_prefix="/academics")
STATUSES = ("Present", "Absent", "Late")


def is_class_teacher(section):
    teacher = current_teacher()
    return bool(teacher) and section.class_teacher_id == teacher.id


def allowed_subjects(section):
    """Subjects whose marks the current user may post for this section."""
    subjects = Subject.query.filter_by(class_id=section.class_id).order_by(Subject.name).all()
    if current_user.role == "admin" or is_class_teacher(section):
        return subjects
    teacher = current_teacher()
    if not teacher:
        return []
    allocated = {a.subject_id for a in
                 TeachingAssignment.query.filter_by(section_id=section.id, teacher_id=teacher.id).all()}
    return [s for s in subjects if s.id in allocated]


def students_of(section_id):
    students = Student.query.filter_by(section_id=section_id).all()
    return sorted(students, key=lambda s: (s.roll_no or 999, s.user.full_name))


@bp.route("/attendance/<int:section_id>", methods=["GET", "POST"])
@role_required("admin", "teacher")
def attendance(section_id):
    section = db.get_or_404(Section, section_id)
    if current_user.role != "admin" and not is_class_teacher(section):
        abort(403)
    try:
        day = date.fromisoformat(request.values.get("date") or date.today().isoformat())
    except ValueError:
        abort(400)
    if day > date.today():
        flash("Attendance cannot be marked for a future date.", "warning")
        day = date.today()
    students = students_of(section.id)
    existing = {s.id: Attendance.query.filter_by(student_id=s.id, date=day).first() for s in students}

    if request.method == "POST":
        check_post()
        if request.form.get("date") != day.isoformat():
            abort(400)
        for student in students:
            status = request.form.get(f"status_{student.id}")
            if status not in STATUSES:
                continue
            record = existing[student.id]
            if record:
                record.status, record.marked_by_id = status, current_user.id
            else:
                db.session.add(Attendance(student_id=student.id, section_id=section.id, date=day,
                                          status=status, marked_by_id=current_user.id))
        db.session.commit()
        flash("Attendance saved.", "success")
        return redirect(url_for("academics.attendance", section_id=section.id, date=day.isoformat()))

    return render_template("academics/attendance.html", section=section, students=students,
                           existing=existing, day=day, today=date.today(), statuses=STATUSES,
                           form=EmptyForm())


@bp.route("/marks/<int:section_id>", methods=["GET", "POST"])
@role_required("admin", "teacher")
def marks(section_id):
    section = db.get_or_404(Section, section_id)
    subjects = allowed_subjects(section)
    if current_user.role != "admin" and not subjects and not is_class_teacher(section):
        abort(403)
    exams = Examination.query.filter_by(class_id=section.class_id).order_by(Examination.exam_date).all()
    exam_id = request.values.get("exam_id", type=int)
    subject_id = request.values.get("subject_id", type=int)
    exam = next((e for e in exams if e.id == exam_id), None)
    subject = next((s for s in subjects if s.id == subject_id), None)
    # A subject or exam that is not in the permitted list is refused, not ignored.
    if (subject_id and not subject) or (exam_id and not exam):
        abort(403)
    students = students_of(section.id)
    existing = {}
    if exam and subject:
        existing = {s.id: Result.query.filter_by(exam_id=exam.id, subject_id=subject.id,
                                                 student_id=s.id).first() for s in students}
    # Teachers cannot change results after the admin has published them.
    locked = bool(exam and exam.published and current_user.role != "admin")
    errors = {}

    if request.method == "POST":
        check_post()
        if not (exam and subject) or locked:
            abort(403)
        values = {}
        for student in students:
            text = request.form.get(f"marks_{student.id}", "").strip()
            if text:
                try:
                    value = float(text)
                    if not 0 <= value <= exam.max_marks:
                        raise ValueError
                    values[student.id] = value
                except ValueError:
                    errors[student.id] = f"Enter a number from 0 to {exam.max_marks}."
            else:
                values[student.id] = None
        if not errors:
            for student_id, value in values.items():
                record = existing.get(student_id)
                if value is None:
                    if record:
                        db.session.delete(record)
                elif record:
                    record.marks, record.entered_by_id = value, current_user.id
                else:
                    db.session.add(Result(exam_id=exam.id, subject_id=subject.id, student_id=student_id,
                                          marks=value, entered_by_id=current_user.id))
            db.session.commit()
            flash("Marks saved.", "success")
            return redirect(url_for("academics.marks", section_id=section.id, exam_id=exam.id,
                                    subject_id=subject.id))
        flash("Nothing was saved. Correct the highlighted marks.", "danger")

    return render_template("academics/marks.html", section=section, exams=exams, subjects=subjects,
                           exam=exam, subject=subject, students=students, existing=existing,
                           locked=locked, errors=errors, form=EmptyForm())
