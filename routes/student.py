from flask import Blueprint, abort, render_template, url_for
from flask_login import current_user

from models import Announcement, Student
from routes.helpers import attendance_summary, published_results, role_required, student_page

bp = Blueprint("student", __name__, url_prefix="/student")


def me():
    # The record comes from the login, never from the URL, so students cannot see each other.
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        abort(403)
    return student


@bp.route("/")
@role_required("student")
def dashboard():
    student = me()
    return render_template("shared/family_dashboard.html", children=[{
        "student": student, "attendance": attendance_summary(student)[1],
        "latest": (published_results(student) or [None])[-1],
        "links": [(label, url_for("student.view", page=page)) for label, page in
                  (("Profile", "profile"), ("Attendance", "attendance"),
                   ("Results", "results"), ("Timetable", "timetable"))],
    }], announcements=Announcement.for_role("student")[:5])


@bp.route("/announcements")
@role_required("student")
def announcements():
    return render_template("shared/announcements.html", items=Announcement.for_role("student"))


@bp.route("/<page>")
@role_required("student")
def view(page):
    return student_page(me(), page, "student")
