from flask import Blueprint, abort, render_template, request
from flask_login import current_user

from extensions import db
from models import Announcement, Section, TeachingAssignment
from models.academic import DAYS
from routes.academics import students_of
from routes.helpers import current_teacher, matches, role_required, table_page, timetable_rows

bp = Blueprint("teacher", __name__, url_prefix="/teacher")


def my_sections():
    """Sections the signed-in teacher is class teacher of, or has a subject in."""
    teacher = current_teacher()
    if not teacher:
        abort(403)
    own = Section.query.filter_by(class_teacher_id=teacher.id).all()
    assignments = TeachingAssignment.query.filter_by(teacher_id=teacher.id).all()
    ids = {s.id for s in own} | {a.section_id for a in assignments}
    cards = []
    for section in Section.query.all():
        if section.id in ids:
            cards.append({"section": section, "class_teacher": section.class_teacher_id == teacher.id,
                          "subjects": [a.subject.name for a in assignments if a.section_id == section.id]})
    return sorted(cards, key=lambda c: (c["section"].school_class.order_no, c["section"].name))


@bp.route("/")
@role_required("teacher")
def dashboard():
    return render_template("teacher/dashboard.html", cards=my_sections(),
                           announcements=Announcement.for_role("teacher")[:5])


@bp.route("/sections/<int:section_id>/students")
@role_required("teacher")
def students(section_id):
    card = next((c for c in my_sections() if c["section"].id == section_id), None)
    if not card:
        abort(403)
    full = card["class_teacher"]  # only the class teacher sees family contact details
    q = request.args.get("q", "").strip()
    headers = ["Roll", "Name", "Admission no."] + (["Parent", "Parent phone"] if full else [])
    rows = []
    for s in students_of(section_id):
        if matches(q, s.user.full_name, s.admission_no):
            cells = [s.roll_no or "-", s.user.full_name, s.admission_no]
            if full:
                cells += [s.parent.user.full_name if s.parent else "-",
                          (s.parent.user.phone or "-") if s.parent else "-"]
            rows.append((cells, []))
    return table_page(f"Students: {card['section'].label}", headers, rows, searchable=True)


@bp.route("/timetable")
@role_required("teacher")
def timetable():
    teacher = current_teacher()
    if not teacher:
        abort(403)
    return render_template("shared/timetable.html", title="My timetable", days=DAYS,
                           rows=timetable_rows(teacher_id=teacher.id), show_section=True)


@bp.route("/announcements")
@role_required("teacher")
def announcements():
    return render_template("shared/announcements.html", items=Announcement.for_role(current_user.role))
