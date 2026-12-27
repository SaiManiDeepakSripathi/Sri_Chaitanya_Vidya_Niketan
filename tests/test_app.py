"""End-to-end checks. Run from the project folder:  python -m pytest -q"""
import io
import re
from datetime import date, timedelta

import pytest

from app import create_app, create_default_admin
from config import Config
from extensions import db
from models import (Admission, Announcement, Attendance, ContactMessage, Examination, GalleryImage,
                    Parent, Result, SchoolClass, Section, SiteSetting, Student, Subject, Teacher,
                    TeachingAssignment, Timetable, User)
from routes.auth import failed_logins

PASSWORD = "test-pass-123"


@pytest.fixture
def app(tmp_path):
    class TestConfig(Config):
        TESTING = True
        SECRET_KEY = "test-only"
        SQLALCHEMY_DATABASE_URI = "sqlite:///" + str(tmp_path / "test.db")
        WTF_CSRF_ENABLED = False
        UPLOAD_FOLDER = str(tmp_path / "uploads")

    failed_logins.clear()
    application = create_app(TestConfig)
    with application.app_context():
        make_data()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


def add(obj):
    db.session.add(obj)
    db.session.flush()
    return obj


def account(username, role):
    user = User(username=username, full_name=username.title(), email=f"{username}@example.com", role=role)
    user.set_password(PASSWORD)
    return add(user)


def make_data():
    account("admin", "admin")
    t1 = add(Teacher(user_id=account("classteacher", "teacher").id, employee_no="T1"))
    t2 = add(Teacher(user_id=account("subjectteacher", "teacher").id, employee_no="T2"))
    add(Teacher(user_id=account("otherteacher", "teacher").id, employee_no="T3"))
    p1 = add(Parent(user_id=account("parent1", "parent").id))
    p2 = add(Parent(user_id=account("parent2", "parent").id))
    cls = SchoolClass.query.filter_by(name="Class 1").first()
    sec = add(Section(class_id=cls.id, name="A", class_teacher_id=t1.id))
    maths = add(Subject(class_id=cls.id, name="Maths"))
    add(Subject(class_id=cls.id, name="English"))
    add(Student(user_id=account("kid1", "student").id, admission_no="A1", section_id=sec.id, parent_id=p1.id))
    add(Student(user_id=account("kid2", "student").id, admission_no="A2", section_id=sec.id, parent_id=p2.id))
    add(TeachingAssignment(section_id=sec.id, subject_id=maths.id, teacher_id=t2.id))
    add(Examination(name="Unit 1", class_id=cls.id, exam_date=date.today(), max_marks=50))
    db.session.commit()


def ids(app):
    with app.app_context():
        def student(n):
            return Student.query.filter_by(admission_no=n).first().id
        return {"sec": Section.query.first().id, "exam": Examination.query.first().id,
                "maths": Subject.query.filter_by(name="Maths").first().id,
                "english": Subject.query.filter_by(name="English").first().id,
                "kid1": student("A1"), "kid2": student("A2")}


def login(app, username, role):
    client = app.test_client()
    response = client.post(f"/login/{role}", data={"username": username, "password": PASSWORD})
    assert response.status_code == 302, f"login failed for {username}"
    return client


def check_links(client, start):
    """Follow every internal link and GET form reachable from a page; none may fail."""
    seen, queue = set(), [start]
    while queue:
        url = queue.pop()
        if url in seen:
            continue
        seen.add(url)
        response = client.get(url)
        assert response.status_code == 200, f"{url} -> {response.status_code}"
        if "text/html" in response.content_type:
            for link in re.findall(r'href="(/[^"#]*)"', response.get_data(as_text=True)):
                if not link.startswith(("/static", "//", "/login/")):
                    queue.append(link.replace("&amp;", "&"))
    return seen


def test_public_pages_and_forms(app):
    client = app.test_client()
    check_links(client, "/")
    for role in ("admin", "teacher", "student", "parent"):
        assert client.get(f"/login/{role}").status_code == 200
    with app.app_context():
        class_id = SchoolClass.query.first().id
    client.post("/admission", data={"student_name": "A", "parent_name": "B", "email": "b@example.com",
                                    "phone": "9876543210", "class_id": class_id, "message": ""})
    client.post("/contact", data={"name": "A", "email": "a@example.com", "subject": "Hi", "message": "Hello"})
    client.post("/contact", data={"name": "A", "email": "bad", "subject": "Hi", "message": "Hello"})
    with app.app_context():
        assert Admission.query.count() == 1
        assert ContactMessage.query.count() == 1


def test_every_dashboard_link_works_and_roles_are_separated(app):
    areas = {"admin": "admin", "teacher": "classteacher", "student": "kid1", "parent": "parent1"}
    for role, username in areas.items():
        client = login(app, username, role)
        check_links(client, f"/{role}/")
        for other in areas:
            if other != role:
                assert client.get(f"/{other}/").status_code == 403
    assert app.test_client().get("/admin/students").status_code == 302


def test_parent_and_student_only_see_their_own_data(app):
    i = ids(app)
    parent = login(app, "parent1", "parent")
    assert parent.get(f"/parent/child/{i['kid1']}/results").status_code == 200
    for page in ("profile", "attendance", "results", "timetable"):
        assert parent.get(f"/parent/child/{i['kid2']}/{page}").status_code == 403
    student = login(app, "kid1", "student")
    assert b"A1" in student.get("/student/profile").data
    assert b"A2" not in student.get("/student/profile").data
    assert student.get(f"/academics/marks/{i['sec']}").status_code == 403


def test_marks_and_attendance_permissions(app):
    i = ids(app)
    url = f"/academics/marks/{i['sec']}"
    marks = {"exam_id": i["exam"], "subject_id": i["maths"], f"marks_{i['kid1']}": "40"}
    subject_teacher = login(app, "subjectteacher", "teacher")
    assert subject_teacher.post(url, data=marks).status_code == 302
    assert subject_teacher.post(url, data=dict(marks, subject_id=i["english"])).status_code == 403
    assert subject_teacher.get(f"/academics/attendance/{i['sec']}").status_code == 403
    other = login(app, "otherteacher", "teacher")
    assert other.post(url, data=marks).status_code == 403
    assert other.get(f"/teacher/sections/{i['sec']}/students").status_code == 403

    class_teacher = login(app, "classteacher", "teacher")
    assert class_teacher.post(url, data=dict(marks, subject_id=i["english"])).status_code == 302
    class_teacher.post(url, data=dict(marks, **{f"marks_{i['kid1']}": "99"}))  # above maximum
    today = date.today().isoformat()
    response = class_teacher.post(f"/academics/attendance/{i['sec']}",
                                  data={"date": today, f"status_{i['kid1']}": "Present"})
    assert response.status_code == 302
    with app.app_context():
        assert Attendance.query.count() == 1
        assert sorted(r.marks for r in Result.query.all()) == [40, 40]

    family = login(app, "parent1", "parent")
    assert b"Unit 1" not in family.get(f"/parent/child/{i['kid1']}/results").data  # not published yet
    with app.app_context():
        db.session.get(Examination, i["exam"]).published = True
        db.session.commit()
    assert b"Unit 1" in family.get(f"/parent/child/{i['kid1']}/results").data
    assert subject_teacher.post(url, data=marks).status_code == 403  # locked after publishing
    assert b"100.0%" in family.get(f"/parent/child/{i['kid1']}/attendance").data


def test_admin_crud(app):
    i = ids(app)
    admin = login(app, "admin", "admin")

    def post(url, **data):
        response = admin.post(url, data=data)
        assert response.status_code == 302, f"{url} -> {response.status_code}"

    with app.app_context():
        class_id = SchoolClass.query.filter_by(name="Class 2").first().id
    post("/admin/teachers/new", full_name="New T", username="newt", email="n@example.com",
         password=PASSWORD, active="y", employee_no="T9")
    with app.app_context():
        teacher_id = Teacher.query.filter_by(employee_no="T9").first().id
    post("/admin/sections/new", class_id=class_id, name="b", class_teacher_id=teacher_id)
    post("/admin/subjects/new", class_id=class_id, name="Science")
    with app.app_context():
        section_id = Section.query.filter_by(class_id=class_id).first().id
        subject_id = Subject.query.filter_by(name="Science").first().id
    post("/admin/allocations", section_id=section_id, subject_id=subject_id, teacher_id=teacher_id)
    post("/admin/timetable", section_id=section_id, subject_id=subject_id, teacher_id=teacher_id,
         day=0, period=1, start_time="09:00", end_time="09:45")
    post("/admin/parents/new", full_name="New P", username="newp", email="p@example.com",
         password=PASSWORD, active="y")
    post("/admin/students/new", full_name="New S", username="news", email="s@example.com",
         password=PASSWORD, active="y", admission_no="A9", section_id=section_id, parent_id=0)
    post("/admin/exams/new", name="Mid term", class_id=class_id, exam_date=date.today().isoformat(), max_marks=100)
    post("/admin/announcements/new", title="Sports day", body="Friday", kind="event", audience="public")
    check_links(admin, "/admin/")
    check_links(admin, "/")

    with app.app_context():
        student_id = Student.query.filter_by(admission_no="A9").first().id
        parent_id = Parent.query.all()[-1].id
        exam_id = Examination.query.filter_by(name="Mid term").first().id
        item_id = Announcement.query.first().id
    admin.post(f"/academics/marks/{section_id}",
               data={"exam_id": exam_id, "subject_id": subject_id, f"marks_{student_id}": "55"})
    admin.post(f"/academics/attendance/{section_id}", data={
        "date": (date.today() - timedelta(days=1)).isoformat(), f"status_{student_id}": "Late"})

    post(f"/admin/students/{student_id}/delete")
    post(f"/admin/parents/{parent_id}/delete")
    post(f"/admin/exams/{exam_id}/delete")
    post(f"/admin/subjects/{subject_id}/delete")
    post(f"/admin/teachers/{teacher_id}/delete")
    post(f"/admin/sections/{section_id}/delete")
    post(f"/admin/announcements/{item_id}/delete")
    post(f"/admin/students/{i['kid1']}/delete")
    with app.app_context():
        assert Student.query.count() == 1
        assert Teacher.query.filter_by(employee_no="T9").first() is None
        assert Section.query.count() == 1
        assert Timetable.query.count() == 0


def test_website_editing_and_uploads(app):
    admin = login(app, "admin", "admin")
    with app.app_context():
        values = {k: v for k, v in SiteSetting.all_values().items() if k != "logo"}
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
    admin.post("/admin/website", data=dict(values, school_name="Renamed School", logo=(io.BytesIO(png), "l.png")))
    admin.post("/admin/gallery", data={"caption": "Day", "image": (io.BytesIO(png), "a.png")})
    admin.post("/admin/gallery", data={"caption": "Bad", "image": (io.BytesIO(b"<svg/>"), "a.png")})
    assert b"Renamed School" in app.test_client().get("/").data
    with app.app_context():
        assert SiteSetting.all_values()["logo"].endswith(".png")
        assert GalleryImage.query.count() == 1


def test_registration_needs_approval_and_passwords_are_hashed(app):
    client = app.test_client()
    client.post("/register", data={"full_name": "P", "username": "fresh", "email": "f@example.com",
                                   "phone": "9876543210", "password": PASSWORD, "confirm": PASSWORD})
    response = client.post("/login/parent", data={"username": "fresh", "password": PASSWORD})
    assert response.status_code == 200
    with app.app_context():
        user = User.query.filter_by(username="fresh").first()
        assert not user.active and PASSWORD not in user.password_hash
        parent_id = Parent.query.filter_by(user_id=user.id).first().id
    admin = login(app, "admin", "admin")
    admin.post(f"/admin/parents/{parent_id}/approve")
    login(app, "fresh", "parent")


def test_csrf_blocks_forged_requests(app):
    app.config["WTF_CSRF_ENABLED"] = True
    response = app.test_client().post("/contact", data={"name": "A", "email": "a@example.com",
                                                        "subject": "x", "message": "y"})
    assert response.status_code == 400


def test_default_admin_must_change_password(app):
    with app.app_context():
        db.session.delete(User.query.filter_by(username="admin").first())
        db.session.commit()
    create_default_admin(app)
    client = app.test_client()
    client.post("/login/admin", data={"username": "admin", "password": "Admin@12345"})
    assert client.get("/admin/").status_code == 302  # blocked until changed
    client.post("/password", data={"current": "Admin@12345", "password": "Admin@12345", "confirm": "Admin@12345"})
    assert client.get("/admin/").status_code == 302
    client.post("/password", data={"current": "Admin@12345", "password": PASSWORD, "confirm": PASSWORD})
    assert client.get("/admin/").status_code == 200
