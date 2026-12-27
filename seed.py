"""Demo data: flask --app app seed-demo"""
import os
import secrets
from datetime import date

import click

from extensions import db
from models import (Announcement, Examination, Parent, SchoolClass, Section, Student, Subject,
                    Teacher, TeachingAssignment, Timetable, User)


def add(obj):
    db.session.add(obj)
    db.session.flush()
    return obj


def seed():
    if os.environ.get("APP_ENV") == "production":
        raise click.ClickException("Demo data is disabled in production.")
    if User.query.count():
        raise click.ClickException("The database already has users. Demo data needs an empty database.")

    password = secrets.token_urlsafe(9)

    def user(username, name, role):
        u = User(username=username, full_name=name, email=f"{username}@example.com", role=role)
        u.set_password(password)
        return add(u)

    user("admin", "Demo Admin", "admin")
    teacher = add(Teacher(user_id=user("teacher", "Demo Teacher", "teacher").id, employee_no="T001"))
    parent = add(Parent(user_id=user("parent", "Demo Parent", "parent").id))
    school_class = SchoolClass.query.filter_by(name="Class 5").first()
    section = add(Section(class_id=school_class.id, name="A", class_teacher_id=teacher.id))
    maths = add(Subject(class_id=school_class.id, name="Mathematics"))
    add(Subject(class_id=school_class.id, name="English"))
    add(Student(user_id=user("student", "Demo Student", "student").id, admission_no="S001",
                roll_no=1, section_id=section.id, parent_id=parent.id))
    add(TeachingAssignment(section_id=section.id, subject_id=maths.id, teacher_id=teacher.id))
    add(Timetable(section_id=section.id, day=0, period=1, start_time="09:00", end_time="09:45",
                  subject_id=maths.id, teacher_id=teacher.id))
    add(Examination(name="Unit Test 1", class_id=school_class.id, exam_date=date.today(), max_marks=50))
    add(Announcement(title="Welcome", body="Welcome to the new school website.", audience="public", kind="news"))
    db.session.commit()
    click.echo(f"Demo users: admin, teacher, student, parent\nPassword for all: {password}")
