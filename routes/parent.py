from flask import Blueprint, abort, render_template, url_for
from flask_login import current_user

from extensions import db
from models import Announcement, Parent, Student
from routes.helpers import attendance_summary, published_results, role_required, student_page

bp = Blueprint("parent", __name__, url_prefix="/parent")


def my_record():
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    if not parent:
        abort(403)
    return parent


@bp.route("/")
@role_required("parent")
def dashboard():
    cards = []
    for child in Student.query.filter_by(parent_id=my_record().id).all():
        cards.append({
            "student": child, "attendance": attendance_summary(child)[1],
            "latest": (published_results(child) or [None])[-1],
            "links": [(label, url_for("parent.view", student_id=child.id, page=page)) for label, page in
                      (("Profile", "profile"), ("Attendance", "attendance"),
                       ("Results & progress", "results"), ("Timetable", "timetable"))],
        })
    return render_template("shared/family_dashboard.html", children=cards,
                           announcements=Announcement.for_role("parent")[:5])


@bp.route("/announcements")
@role_required("parent")
def announcements():
    return render_template("shared/announcements.html", items=Announcement.for_role("parent"))


@bp.route("/child/<int:student_id>/<page>")
@role_required("parent")
def view(student_id, page):
    child = db.get_or_404(Student, student_id)
    if child.parent_id != my_record().id:
        abort(403)
    return student_page(child, page, "parent")
