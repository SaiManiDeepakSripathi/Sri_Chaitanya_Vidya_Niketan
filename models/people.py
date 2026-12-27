from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), default="")
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False)  # admin, teacher, student, parent
    active = db.Column(db.Boolean, nullable=False, default=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Teacher(db.Model):
    __tablename__ = "teachers"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    employee_no = db.Column(db.String(30), unique=True, nullable=False)
    qualification = db.Column(db.String(100), default="")
    user = db.relationship("User")


class Parent(db.Model):
    __tablename__ = "parents"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    address = db.Column(db.String(200), default="")
    user = db.relationship("User")


class Student(db.Model):
    __tablename__ = "students"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    admission_no = db.Column(db.String(30), unique=True, nullable=False)
    roll_no = db.Column(db.Integer)
    date_of_birth = db.Column(db.Date)
    address = db.Column(db.String(200), default="")
    section_id = db.Column(db.Integer, db.ForeignKey("sections.id"), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey("parents.id"))
    user = db.relationship("User")
    section = db.relationship("Section", backref="students")
    parent = db.relationship("Parent", backref="children")
