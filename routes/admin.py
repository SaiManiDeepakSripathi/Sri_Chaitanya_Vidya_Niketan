from flask import Blueprint, abort, flash, render_template, request, url_for

from extensions import db
from forms import (AnnouncementForm, AssignmentForm, ClassForm, ExamForm, GalleryForm, ParentForm,
                   SectionForm, SettingsForm, StudentForm, SubjectForm, TeacherForm, TimetableForm)
from models import (Admission, Announcement, Attendance, ContactMessage, Examination, GalleryImage,
                    Parent, Result, SchoolClass, Section, SiteSetting, Student, Subject, Teacher,
                    TeachingAssignment, Timetable, User)
from models.academic import DAYS
from routes.helpers import (check_post, done, form_page, matches, remove_image, role_required,
                            save_and_go, save_image, table_page)

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.before_request
@role_required("admin")
def admin_only():
    """Protects every page in this blueprint."""


# ---------- helpers ----------
def classes():
    return SchoolClass.query.order_by(SchoolClass.order_no).all()


def sections():
    return sorted(Section.query.all(), key=lambda s: (s.school_class.order_no, s.name))


def teachers():
    return sorted(Teacher.query.all(), key=lambda t: t.user.full_name)


def class_choices():
    return [(0, "Choose a class")] + [(c.id, c.name) for c in classes()]


def teacher_choices(blank):
    return [(0, blank)] + [(t.id, f"{t.user.full_name} ({t.employee_no})") for t in teachers()]


def edit_delete(edit, delete, item_id):
    return [("Edit", url_for(edit, item_id=item_id), "outline-primary", "get"),
            ("Delete", url_for(delete, item_id=item_id), "outline-danger", "post")]


def rows_in(model, **filters):
    return model.query.filter_by(**filters).all()


def delete_all(items):
    for item in items:
        db.session.delete(item)
    db.session.flush()


# ---------- dashboard ----------
@bp.route("/")
def dashboard():
    stats = [("Students", Student.query.count(), "people", "admin.students"),
             ("Teachers", Teacher.query.count(), "person-badge", "admin.teachers"),
             ("Parents", Parent.query.count(), "house-heart", "admin.parents"),
             ("Sections", Section.query.count(), "grid", "admin.section_list"),
             ("New admissions", Admission.query.filter_by(status="New").count(), "envelope-paper", "admin.admissions"),
             ("Messages", ContactMessage.query.count(), "chat-dots", "admin.messages")]
    return render_template("admin/dashboard.html", stats=stats,
                           pending=User.query.filter_by(role="parent", active=False).count(),
                           without_teacher=[s for s in sections() if not s.class_teacher_id])


# ---------- people: students, teachers, parents ----------
def save_account(form, role, user=None):
    """Create or update the login account. Returns None if the username is taken."""
    username = form.username.data.strip().lower()
    other = User.query.filter_by(username=username).first()
    if other and (user is None or other.id != user.id):
        flash("That username is already used.", "danger")
        return None
    if user is None:
        if not form.password.data:
            flash("Set a password for the new account.", "danger")
            return None
        user = User(username=username, role=role)
    user.username = username
    user.full_name = form.full_name.data.strip()
    user.email = form.email.data.strip()
    user.phone = (form.phone.data or "").strip()
    user.active = bool(form.active.data)
    if form.password.data:
        user.set_password(form.password.data)
    db.session.add(user)
    db.session.flush()
    return user


def account_data(user):
    return {k: getattr(user, k) for k in ("full_name", "username", "email", "phone", "active")}


def unique_number(model, field, value, current):
    other = model.query.filter_by(**{field: value}).first()
    if other and (current is None or other.id != current.id):
        flash("That number is already used.", "danger")
        return False
    return True


@bp.route("/students")
def students():
    q = request.args.get("q", "").strip()
    section_id = request.args.get("section", type=int)
    rows = []
    for s in sorted(Student.query.all(), key=lambda s: (s.section.school_class.order_no, s.section.name, s.roll_no or 999)):
        if (not section_id or s.section_id == section_id) and matches(q, s.user.full_name, s.admission_no, s.user.username):
            rows.append(([s.admission_no, s.user.full_name, s.section.label, s.roll_no or "-",
                          s.parent.user.full_name if s.parent else "-", "Active" if s.user.active else "Inactive"],
                         edit_delete("admin.student_edit", "admin.student_delete", s.id)))
    return table_page("Students", ["Admission no.", "Name", "Class", "Roll", "Parent", "Status"], rows,
                      searchable=True, add_url=url_for("admin.student_edit"),
                      filter_name="section", filter_options=[(s.id, s.label) for s in sections()])


@bp.route("/students/new", methods=["GET", "POST"])
@bp.route("/students/<int:item_id>", methods=["GET", "POST"])
def student_edit(item_id=None):
    student = db.get_or_404(Student, item_id) if item_id else None
    initial = {}
    if student:
        initial = account_data(student.user)
        initial.update(admission_no=student.admission_no, roll_no=student.roll_no, address=student.address,
                       date_of_birth=student.date_of_birth, section_id=student.section_id,
                       parent_id=student.parent_id or 0)
    form = StudentForm(data=initial)
    form.section_id.choices = [(0, "Choose a section")] + [(s.id, s.label) for s in sections()]
    form.parent_id.choices = [(0, "No parent linked")] + [
        (p.id, f"{p.user.full_name} ({p.user.username})") for p in Parent.query.all()]
    if form.validate_on_submit():
        number = form.admission_no.data.strip()
        if unique_number(Student, "admission_no", number, student):
            user = save_account(form, "student", student.user if student else None)
            if user:
                record = student or Student(user_id=user.id)
                record.admission_no, record.roll_no = number, form.roll_no.data
                record.section_id, record.parent_id = form.section_id.data, form.parent_id.data or None
                record.date_of_birth, record.address = form.date_of_birth.data, form.address.data or ""
                db.session.add(record)
                return save_and_go("Student saved.", "admin.students")
    return form_page("Edit student" if student else "Add student", form, url_for("admin.students"))


@bp.route("/students/<int:item_id>/delete", methods=["POST"])
def student_delete(item_id):
    check_post()
    student = db.get_or_404(Student, item_id)
    user = student.user
    delete_all(rows_in(Attendance, student_id=student.id) + rows_in(Result, student_id=student.id))
    delete_all([student])
    remove_user(user)
    return save_and_go("Student deleted.", "admin.students")


def remove_user(user):
    for record in rows_in(Attendance, marked_by_id=user.id):
        record.marked_by_id = None
    for record in rows_in(Result, entered_by_id=user.id):
        record.entered_by_id = None
    db.session.flush()
    delete_all([user])


@bp.route("/teachers", endpoint="teachers")
def teachers_list():
    q = request.args.get("q", "").strip()
    rows = []
    for t in teachers():
        if matches(q, t.user.full_name, t.employee_no, t.user.username):
            charge = ", ".join(s.label for s in rows_in(Section, class_teacher_id=t.id)) or "-"
            rows.append(([t.employee_no, t.user.full_name, t.user.phone or "-", charge,
                          "Active" if t.user.active else "Inactive"],
                         edit_delete("admin.teacher_edit", "admin.teacher_delete", t.id)))
    return table_page("Teachers", ["Employee no.", "Name", "Phone", "Class teacher of", "Status"], rows,
                      searchable=True, add_url=url_for("admin.teacher_edit"))


@bp.route("/teachers/new", methods=["GET", "POST"])
@bp.route("/teachers/<int:item_id>", methods=["GET", "POST"])
def teacher_edit(item_id=None):
    teacher = db.get_or_404(Teacher, item_id) if item_id else None
    initial = {}
    if teacher:
        initial = account_data(teacher.user)
        initial.update(employee_no=teacher.employee_no, qualification=teacher.qualification)
    form = TeacherForm(data=initial)
    if form.validate_on_submit():
        number = form.employee_no.data.strip()
        if unique_number(Teacher, "employee_no", number, teacher):
            user = save_account(form, "teacher", teacher.user if teacher else None)
            if user:
                record = teacher or Teacher(user_id=user.id)
                record.employee_no, record.qualification = number, form.qualification.data or ""
                db.session.add(record)
                return save_and_go("Teacher saved.", "admin.teachers")
    return form_page("Edit teacher" if teacher else "Add teacher", form, url_for("admin.teachers"))


@bp.route("/teachers/<int:item_id>/delete", methods=["POST"])
def teacher_delete(item_id):
    check_post()
    teacher = db.get_or_404(Teacher, item_id)
    user = teacher.user
    for section in rows_in(Section, class_teacher_id=teacher.id):
        section.class_teacher_id = None
    for period in rows_in(Timetable, teacher_id=teacher.id):
        period.teacher_id = None
    delete_all(rows_in(TeachingAssignment, teacher_id=teacher.id))
    delete_all([teacher])
    remove_user(user)
    return save_and_go("Teacher deleted. Allocate a replacement where needed.", "admin.teachers")


@bp.route("/parents")
def parents():
    q = request.args.get("q", "").strip()
    rows = []
    for p in sorted(Parent.query.all(), key=lambda p: (p.user.active, p.user.full_name)):
        if matches(q, p.user.full_name, p.user.username, p.user.phone):
            children = ", ".join(c.user.full_name for c in rows_in(Student, parent_id=p.id)) or "-"
            actions = edit_delete("admin.parent_edit", "admin.parent_delete", p.id)
            if not p.user.active:
                actions.insert(0, ("Approve", url_for("admin.parent_approve", item_id=p.id), "success", "post"))
            rows.append(([p.user.full_name, p.user.username, p.user.phone or "-", children,
                          "Active" if p.user.active else "Awaiting approval / inactive"], actions))
    return table_page("Parents", ["Name", "Username", "Phone", "Children", "Status"], rows,
                      searchable=True, add_url=url_for("admin.parent_edit"),
                      note="To link a child, edit the student and choose the parent.")


@bp.route("/parents/new", methods=["GET", "POST"])
@bp.route("/parents/<int:item_id>", methods=["GET", "POST"])
def parent_edit(item_id=None):
    parent = db.get_or_404(Parent, item_id) if item_id else None
    initial = {}
    if parent:
        initial = account_data(parent.user)
        initial.update(address=parent.address)
    form = ParentForm(data=initial)
    if form.validate_on_submit():
        user = save_account(form, "parent", parent.user if parent else None)
        if user:
            record = parent or Parent(user_id=user.id)
            record.address = form.address.data or ""
            db.session.add(record)
            return save_and_go("Parent saved.", "admin.parents")
    return form_page("Edit parent" if parent else "Add parent", form, url_for("admin.parents"))


@bp.route("/parents/<int:item_id>/approve", methods=["POST"])
def parent_approve(item_id):
    check_post()
    db.get_or_404(Parent, item_id).user.active = True
    return save_and_go("Parent account approved. Now link the child from Students.", "admin.parents")


@bp.route("/parents/<int:item_id>/delete", methods=["POST"])
def parent_delete(item_id):
    check_post()
    parent = db.get_or_404(Parent, item_id)
    user = parent.user
    for child in rows_in(Student, parent_id=parent.id):
        child.parent_id = None
    db.session.flush()
    delete_all([parent])
    remove_user(user)
    return save_and_go("Parent deleted.", "admin.parents")


# ---------- classes, sections, subjects ----------
@bp.route("/classes")
def class_list():
    rows = [([c.name, ", ".join(sorted(s.name for s in rows_in(Section, class_id=c.id))) or "-",
              len(rows_in(Subject, class_id=c.id))],
             edit_delete("admin.class_edit", "admin.class_delete", c.id)) for c in classes()]
    return table_page("Classes", ["Class", "Sections", "Subjects"], rows, add_url=url_for("admin.class_edit"))


@bp.route("/classes/new", methods=["GET", "POST"])
@bp.route("/classes/<int:item_id>", methods=["GET", "POST"])
def class_edit(item_id=None):
    item = db.get_or_404(SchoolClass, item_id) if item_id else None
    form = ClassForm(obj=item)
    if form.validate_on_submit():
        name = form.name.data.strip()
        other = SchoolClass.query.filter_by(name=name).first()
        if other and (not item or other.id != item.id):
            flash("That class already exists.", "danger")
        else:
            record = item or SchoolClass()
            record.name, record.order_no = name, form.order_no.data
            db.session.add(record)
            return save_and_go("Class saved.", "admin.class_list")
    return form_page("Edit class" if item else "Add class", form, url_for("admin.class_list"))


@bp.route("/classes/<int:item_id>/delete", methods=["POST"])
def class_delete(item_id):
    check_post()
    item = db.get_or_404(SchoolClass, item_id)
    if rows_in(Section, class_id=item.id) or rows_in(Subject, class_id=item.id) or rows_in(Examination, class_id=item.id):
        return done("Remove this class's sections, subjects and exams first.", "admin.class_list", "danger")
    for enquiry in rows_in(Admission, class_id=item.id):
        enquiry.class_id = None
    db.session.flush()
    delete_all([item])
    return save_and_go("Class deleted.", "admin.class_list")


@bp.route("/sections")
def section_list():
    rows = []
    for s in sections():
        actions = [("Attendance", url_for("academics.attendance", section_id=s.id), "outline-success", "get"),
                   ("Marks", url_for("academics.marks", section_id=s.id), "outline-success", "get")]
        rows.append(([s.label, s.class_teacher.user.full_name if s.class_teacher else "Not allocated",
                      len(rows_in(Student, section_id=s.id))],
                     actions + edit_delete("admin.section_edit", "admin.section_delete", s.id)))
    return table_page("Sections & class teachers", ["Section", "Class teacher", "Students"], rows,
                      add_url=url_for("admin.section_edit"))


@bp.route("/sections/new", methods=["GET", "POST"])
@bp.route("/sections/<int:item_id>", methods=["GET", "POST"])
def section_edit(item_id=None):
    item = db.get_or_404(Section, item_id) if item_id else None
    form = SectionForm(obj=item)
    form.class_id.choices = class_choices()
    form.class_teacher_id.choices = teacher_choices("Not allocated")
    if form.validate_on_submit():
        name = form.name.data.strip().upper()
        other = Section.query.filter_by(class_id=form.class_id.data, name=name).first()
        busy = Section.query.filter_by(class_teacher_id=form.class_teacher_id.data).first() \
            if form.class_teacher_id.data else None
        if other and (not item or other.id != item.id):
            flash("That section already exists.", "danger")
        elif busy and (not item or busy.id != item.id):
            flash(f"That teacher is already class teacher of {busy.label}.", "danger")
        elif item and item.class_id != form.class_id.data:
            flash("A section cannot be moved to another class. Create a new one.", "danger")
        else:
            record = item or Section(class_id=form.class_id.data)
            record.name, record.class_teacher_id = name, form.class_teacher_id.data or None
            db.session.add(record)
            return save_and_go("Section saved.", "admin.section_list")
    return form_page("Edit section" if item else "Add section", form, url_for("admin.section_list"))


@bp.route("/sections/<int:item_id>/delete", methods=["POST"])
def section_delete(item_id):
    check_post()
    item = db.get_or_404(Section, item_id)
    if rows_in(Student, section_id=item.id):
        return done("Move or delete this section's students first.", "admin.section_list", "danger")
    for record in rows_in(Attendance, section_id=item.id):
        record.section_id = None
    delete_all(rows_in(TeachingAssignment, section_id=item.id) + rows_in(Timetable, section_id=item.id))
    delete_all([item])
    return save_and_go("Section deleted.", "admin.section_list")


@bp.route("/subjects")
def subjects():
    class_id = request.args.get("class_id", type=int)
    items = sorted(Subject.query.all(), key=lambda s: (s.school_class.order_no, s.name))
    rows = [([s.school_class.name, s.name], edit_delete("admin.subject_edit", "admin.subject_delete", s.id))
            for s in items if not class_id or s.class_id == class_id]
    return table_page("Subjects", ["Class", "Subject"], rows, add_url=url_for("admin.subject_edit"),
                      filter_name="class_id", filter_options=[(c.id, c.name) for c in classes()])


@bp.route("/subjects/new", methods=["GET", "POST"])
@bp.route("/subjects/<int:item_id>", methods=["GET", "POST"])
def subject_edit(item_id=None):
    item = db.get_or_404(Subject, item_id) if item_id else None
    form = SubjectForm(obj=item)
    form.class_id.choices = class_choices()
    if form.validate_on_submit():
        name = form.name.data.strip()
        other = Subject.query.filter_by(class_id=form.class_id.data, name=name).first()
        if other and (not item or other.id != item.id):
            flash("That subject already exists for the class.", "danger")
        elif item and item.class_id != form.class_id.data:
            flash("A subject cannot be moved to another class. Create a new one.", "danger")
        else:
            record = item or Subject(class_id=form.class_id.data)
            record.name = name
            db.session.add(record)
            return save_and_go("Subject saved.", "admin.subjects")
    return form_page("Edit subject" if item else "Add subject", form, url_for("admin.subjects"))


@bp.route("/subjects/<int:item_id>/delete", methods=["POST"])
def subject_delete(item_id):
    check_post()
    item = db.get_or_404(Subject, item_id)
    if rows_in(Result, subject_id=item.id):
        return done("This subject has marks recorded and cannot be deleted.", "admin.subjects", "danger")
    delete_all(rows_in(TeachingAssignment, subject_id=item.id) + rows_in(Timetable, subject_id=item.id))
    delete_all([item])
    return save_and_go("Subject deleted.", "admin.subjects")


# ---------- staff allocation and timetable ----------
def fill_allocation_choices(form, teacher_blank):
    form.section_id.choices = [(0, "Choose a section")] + [(s.id, s.label) for s in sections()]
    subject_items = sorted(Subject.query.all(), key=lambda s: (s.school_class.order_no, s.name))
    form.subject_id.choices = [(0, "Choose a subject")] + [
        (s.id, f"{s.school_class.name}: {s.name}") for s in subject_items]
    form.teacher_id.choices = teacher_choices(teacher_blank)


def subject_fits(form):
    section = db.session.get(Section, form.section_id.data)
    subject = db.session.get(Subject, form.subject_id.data)
    if section.class_id != subject.class_id:
        flash("Choose a subject that belongs to the section's class.", "danger")
        return False
    return True


@bp.route("/allocations", methods=["GET", "POST"])
def allocations():
    form = AssignmentForm()
    fill_allocation_choices(form, "Choose a teacher")
    if form.validate_on_submit() and subject_fits(form):
        record = TeachingAssignment.query.filter_by(
            section_id=form.section_id.data, subject_id=form.subject_id.data).first()
        record = record or TeachingAssignment(section_id=form.section_id.data, subject_id=form.subject_id.data)
        record.teacher_id = form.teacher_id.data
        db.session.add(record)
        return save_and_go("Teacher allocated.", "admin.allocations")
    rows = [([a.section.label, a.subject.name, a.teacher.user.full_name],
             [("Remove", url_for("admin.allocation_delete", item_id=a.id), "outline-danger", "post")])
            for a in sorted(TeachingAssignment.query.all(),
                            key=lambda a: (a.section.school_class.order_no, a.section.name, a.subject.name))]
    return table_page("Marks allocation (subject teachers)", ["Section", "Subject", "Teacher"], rows,
                      form=form, note="Only the allocated teacher, the class teacher and the admin can post marks.")


@bp.route("/allocations/<int:item_id>/delete", methods=["POST"])
def allocation_delete(item_id):
    check_post()
    delete_all([db.get_or_404(TeachingAssignment, item_id)])
    return save_and_go("Allocation removed.", "admin.allocations")


@bp.route("/timetable", methods=["GET", "POST"])
def timetable():
    form = TimetableForm()
    fill_allocation_choices(form, "No teacher")
    form.teacher_id.validators = []
    form.day.choices = list(enumerate(DAYS))
    if form.validate_on_submit() and subject_fits(form):
        key = dict(section_id=form.section_id.data, day=form.day.data, period=form.period.data)
        record = Timetable.query.filter_by(**key).first() or Timetable(**key)
        teacher_id = form.teacher_id.data or None
        clash = teacher_id and any(
            t.id != record.id and t.start_time < form.end_time.data and form.start_time.data < t.end_time
            for t in rows_in(Timetable, teacher_id=teacher_id, day=form.day.data))
        if form.start_time.data >= form.end_time.data:
            flash("End time must be after start time.", "danger")
        elif clash:
            flash("That teacher already has a class at this time.", "danger")
        else:
            record.subject_id, record.teacher_id = form.subject_id.data, teacher_id
            record.start_time, record.end_time = form.start_time.data, form.end_time.data
            db.session.add(record)
            return save_and_go("Timetable saved.", "admin.timetable")
    section_id = request.args.get("section", type=int)
    items = sorted(Timetable.query.all(),
                   key=lambda t: (t.section.school_class.order_no, t.section.name, t.day, t.period))
    rows = [([t.section.label, t.day_name, t.period, f"{t.start_time}-{t.end_time}", t.subject.name,
              t.teacher.user.full_name if t.teacher else "-"],
             [("Delete", url_for("admin.timetable_delete", item_id=t.id), "outline-danger", "post")])
            for t in items if not section_id or t.section_id == section_id]
    return table_page("Timetable", ["Section", "Day", "Period", "Time", "Subject", "Teacher"], rows,
                      form=form, note="Saving the same section, day and period replaces that entry.",
                      filter_name="section", filter_options=[(s.id, s.label) for s in sections()])


@bp.route("/timetable/<int:item_id>/delete", methods=["POST"])
def timetable_delete(item_id):
    check_post()
    delete_all([db.get_or_404(Timetable, item_id)])
    return save_and_go("Period deleted.", "admin.timetable")


# ---------- examinations ----------
@bp.route("/exams")
def exams():
    class_id = request.args.get("class_id", type=int)
    items = sorted(Examination.query.all(), key=lambda e: e.exam_date, reverse=True)
    rows = [([e.name, e.school_class.name, e.exam_date.strftime("%d %b %Y"), e.max_marks,
              "Published" if e.published else "Draft"],
             edit_delete("admin.exam_edit", "admin.exam_delete", e.id))
            for e in items if not class_id or e.class_id == class_id]
    return table_page("Examinations", ["Name", "Class", "Date", "Max marks", "Results"], rows,
                      add_url=url_for("admin.exam_edit"), note="Enter marks from Sections > Marks.",
                      filter_name="class_id", filter_options=[(c.id, c.name) for c in classes()])


@bp.route("/exams/new", methods=["GET", "POST"])
@bp.route("/exams/<int:item_id>", methods=["GET", "POST"])
def exam_edit(item_id=None):
    item = db.get_or_404(Examination, item_id) if item_id else None
    form = ExamForm(obj=item)
    form.class_id.choices = class_choices()
    if form.validate_on_submit():
        existing = rows_in(Result, exam_id=item.id) if item else []
        if existing and item.class_id != form.class_id.data:
            flash("Marks exist, so the class cannot be changed.", "danger")
        elif existing and max(r.marks for r in existing) > form.max_marks.data:
            flash("Some recorded marks are higher than that maximum.", "danger")
        else:
            record = item or Examination()
            record.name, record.class_id = form.name.data.strip(), form.class_id.data
            record.exam_date, record.max_marks = form.exam_date.data, form.max_marks.data
            record.published = bool(form.published.data)
            db.session.add(record)
            return save_and_go("Examination saved.", "admin.exams")
    return form_page("Edit examination" if item else "Add examination", form, url_for("admin.exams"))


@bp.route("/exams/<int:item_id>/delete", methods=["POST"])
def exam_delete(item_id):
    check_post()
    item = db.get_or_404(Examination, item_id)
    delete_all(rows_in(Result, exam_id=item.id))
    delete_all([item])
    return save_and_go("Examination and its marks deleted.", "admin.exams")


# ---------- announcements, admissions, messages ----------
@bp.route("/announcements")
def announcements():
    q = request.args.get("q", "").strip()
    rows = [([a.title, a.kind.title(), a.audience.title(), a.created_at.strftime("%d %b %Y")],
             edit_delete("admin.announcement_edit", "admin.announcement_delete", a.id))
            for a in Announcement.query.order_by(Announcement.id.desc()).all() if matches(q, a.title, a.body)]
    return table_page("Announcements, events & achievements", ["Title", "Type", "Audience", "Posted"], rows,
                      searchable=True, add_url=url_for("admin.announcement_edit"))


@bp.route("/announcements/new", methods=["GET", "POST"])
@bp.route("/announcements/<int:item_id>", methods=["GET", "POST"])
def announcement_edit(item_id=None):
    item = db.get_or_404(Announcement, item_id) if item_id else None
    form = AnnouncementForm(obj=item)
    if form.validate_on_submit():
        record = item or Announcement()
        for name in ("title", "body", "kind", "audience", "event_date"):
            setattr(record, name, getattr(form, name).data)
        db.session.add(record)
        return save_and_go("Saved.", "admin.announcements")
    return form_page("Edit announcement" if item else "Add announcement", form, url_for("admin.announcements"))


@bp.route("/announcements/<int:item_id>/delete", methods=["POST"])
def announcement_delete(item_id):
    check_post()
    delete_all([db.get_or_404(Announcement, item_id)])
    return save_and_go("Deleted.", "admin.announcements")


@bp.route("/admissions")
def admissions():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    rows = []
    for a in Admission.query.order_by(Admission.id.desc()).all():
        if (status and a.status != status) or not matches(q, a.student_name, a.parent_name, a.phone):
            continue
        actions = [(label, url_for("admin.admission_status", item_id=a.id, status=label), "outline-primary", "post")
                   for label in ("Contacted", "Accepted", "Rejected") if label != a.status]
        actions.append(("Delete", url_for("admin.admission_delete", item_id=a.id), "outline-danger", "post"))
        rows.append(([a.student_name, a.school_class.name if a.school_class else "-", a.parent_name,
                      a.phone, a.email, a.message or "-", a.status], actions))
    return table_page("Admission enquiries", ["Child", "Class", "Parent", "Phone", "Email", "Message", "Status"],
                      rows, searchable=True, filter_name="status",
                      filter_options=[(s, s) for s in ("New", "Contacted", "Accepted", "Rejected")])


@bp.route("/admissions/<int:item_id>/status/<status>", methods=["POST"])
def admission_status(item_id, status):
    check_post()
    if status not in ("Contacted", "Accepted", "Rejected"):
        abort(400)
    db.get_or_404(Admission, item_id).status = status
    return save_and_go("Status updated.", "admin.admissions")


@bp.route("/admissions/<int:item_id>/delete", methods=["POST"])
def admission_delete(item_id):
    check_post()
    delete_all([db.get_or_404(Admission, item_id)])
    return save_and_go("Enquiry deleted.", "admin.admissions")


@bp.route("/messages")
def messages():
    q = request.args.get("q", "").strip()
    rows = [([m.created_at.strftime("%d %b %Y"), m.name, m.email, m.subject, m.message],
             [("Delete", url_for("admin.message_delete", item_id=m.id), "outline-danger", "post")])
            for m in ContactMessage.query.order_by(ContactMessage.id.desc()).all()
            if matches(q, m.name, m.email, m.subject, m.message)]
    return table_page("Contact messages", ["Date", "Name", "Email", "Subject", "Message"], rows, searchable=True)


@bp.route("/messages/<int:item_id>/delete", methods=["POST"])
def message_delete(item_id):
    check_post()
    delete_all([db.get_or_404(ContactMessage, item_id)])
    return save_and_go("Message deleted.", "admin.messages")


# ---------- website content and gallery ----------
@bp.route("/website", methods=["GET", "POST"])
def website():
    current = SiteSetting.all_values()
    form = SettingsForm(data={k: v for k, v in current.items() if k != "logo"})
    if form.validate_on_submit():
        upload = form.logo.data
        logo = save_image(upload)
        if upload and getattr(upload, "filename", "") and not logo:
            flash("The logo must be a JPG, PNG or WEBP picture.", "danger")
        else:
            for field in form:
                if field.name not in ("logo", "submit", "csrf_token"):
                    SiteSetting.save(field.name, field.data.strip())
            if logo:
                remove_image(current["logo"])
                SiteSetting.save("logo", logo)
            return save_and_go("Website updated.", "admin.website")
    return form_page("Website content", form, url_for("admin.dashboard"))


@bp.route("/gallery", methods=["GET", "POST"])
def gallery():
    form = GalleryForm()
    if form.validate_on_submit():
        name = save_image(form.image.data)
        if name:
            db.session.add(GalleryImage(caption=form.caption.data.strip(), filename=name))
            return save_and_go("Photo uploaded.", "admin.gallery")
        flash("Choose a JPG, PNG or WEBP picture.", "danger")
    rows = [([g.caption, g.filename],
             [("View", url_for("static", filename="images/uploads/" + g.filename), "outline-primary", "get"),
              ("Delete", url_for("admin.gallery_delete", item_id=g.id), "outline-danger", "post")])
            for g in GalleryImage.query.order_by(GalleryImage.id.desc()).all()]
    return table_page("Photo gallery", ["Caption", "File"], rows, form=form,
                      note="Upload only photos you have permission to publish.")


@bp.route("/gallery/<int:item_id>/delete", methods=["POST"])
def gallery_delete(item_id):
    check_post()
    item = db.get_or_404(GalleryImage, item_id)
    remove_image(item.filename)
    delete_all([item])
    return save_and_go("Photo deleted.", "admin.gallery")
