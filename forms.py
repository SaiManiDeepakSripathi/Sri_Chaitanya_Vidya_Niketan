from flask_wtf import FlaskForm
from flask_wtf.file import FileField
from wtforms import (BooleanField, DateField, IntegerField, PasswordField, SelectField, StringField,
                     SubmitField, TextAreaField)
from wtforms.validators import DataRequired, EqualTo, InputRequired, Length, NumberRange, Optional, Regexp

EMAIL = Regexp(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", message="Enter a valid email address.")
PHONE = Regexp(r"^\+?[0-9 \-]{7,15}$", message="Enter a valid phone number.")
TIME = Regexp(r"^([01]\d|2[0-3]):[0-5]\d$", message="Use 24-hour time, for example 09:30.")
USERNAME = Regexp(r"^[A-Za-z0-9._\-]+$", message="Use letters, numbers, dot, dash or underscore.")


def required(length=100):
    return [DataRequired(), Length(max=length)]


class EmptyForm(FlaskForm):
    """CSRF protection for buttons and grid pages."""


class LoginForm(FlaskForm):
    username = StringField("Username", validators=required(50))
    password = PasswordField("Password", validators=required(128))
    submit = SubmitField("Sign in")


class PasswordForm(FlaskForm):
    current = PasswordField("Current password", validators=required(128))
    password = PasswordField("New password", validators=[DataRequired(), Length(min=8, max=128)])
    confirm = PasswordField("Repeat new password",
                            validators=[DataRequired(), EqualTo("password", message="Passwords do not match.")])
    submit = SubmitField("Change password")


class RegisterForm(FlaskForm):
    full_name = StringField("Your full name", validators=required())
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=50), USERNAME])
    email = StringField("Email", validators=required(120) + [EMAIL])
    phone = StringField("Phone", validators=[DataRequired(), PHONE])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=128)])
    confirm = PasswordField("Repeat password",
                            validators=[DataRequired(), EqualTo("password", message="Passwords do not match.")])
    submit = SubmitField("Request parent account")


class AccountForm(FlaskForm):
    full_name = StringField("Full name", validators=required())
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=50), USERNAME])
    email = StringField("Email", validators=required(120) + [EMAIL])
    phone = StringField("Phone", validators=[Optional(), PHONE])
    password = PasswordField("Password (leave blank to keep the current one)",
                             validators=[Optional(), Length(min=8, max=128)])
    active = BooleanField("Account is active (can sign in)", default=True)


class TeacherForm(AccountForm):
    employee_no = StringField("Employee number", validators=required(30))
    qualification = StringField("Qualification", validators=[Length(max=100)])
    submit = SubmitField("Save teacher")


class ParentForm(AccountForm):
    address = StringField("Address", validators=[Length(max=200)])
    submit = SubmitField("Save parent")


class StudentForm(AccountForm):
    admission_no = StringField("Admission number", validators=required(30))
    roll_no = IntegerField("Roll number", validators=[Optional(), NumberRange(1, 999)])
    section_id = SelectField("Class and section", coerce=int, validators=[NumberRange(min=1, message="Choose a section.")])
    parent_id = SelectField("Parent", coerce=int)
    date_of_birth = DateField("Date of birth", validators=[Optional()])
    address = StringField("Address", validators=[Length(max=200)])
    submit = SubmitField("Save student")


class ClassForm(FlaskForm):
    name = StringField("Class name", validators=required(30))
    order_no = IntegerField("Display order", validators=[InputRequired(), NumberRange(0, 100)])
    submit = SubmitField("Save class")


class SectionForm(FlaskForm):
    class_id = SelectField("Class", coerce=int, validators=[NumberRange(min=1, message="Choose a class.")])
    name = StringField("Section name (A, B, ...)", validators=required(10))
    class_teacher_id = SelectField("Class teacher", coerce=int)
    submit = SubmitField("Save section")


class SubjectForm(FlaskForm):
    class_id = SelectField("Class", coerce=int, validators=[NumberRange(min=1, message="Choose a class.")])
    name = StringField("Subject name", validators=required(50))
    submit = SubmitField("Save subject")


class AssignmentForm(FlaskForm):
    section_id = SelectField("Section", coerce=int, validators=[NumberRange(min=1, message="Choose a section.")])
    subject_id = SelectField("Subject", coerce=int, validators=[NumberRange(min=1, message="Choose a subject.")])
    teacher_id = SelectField("Teacher", coerce=int, validators=[NumberRange(min=1, message="Choose a teacher.")])
    submit = SubmitField("Allocate teacher")


class TimetableForm(AssignmentForm):
    day = SelectField("Day", coerce=int)
    period = IntegerField("Period", validators=[InputRequired(), NumberRange(1, 12)])
    start_time = StringField("Start time (HH:MM)", validators=[DataRequired(), TIME])
    end_time = StringField("End time (HH:MM)", validators=[DataRequired(), TIME])
    submit = SubmitField("Save period")


class ExamForm(FlaskForm):
    name = StringField("Examination name", validators=required(60))
    class_id = SelectField("Class", coerce=int, validators=[NumberRange(min=1, message="Choose a class.")])
    exam_date = DateField("Date", validators=[DataRequired()])
    max_marks = IntegerField("Maximum marks per subject", validators=[InputRequired(), NumberRange(1, 1000)])
    published = BooleanField("Publish results to students and parents")
    submit = SubmitField("Save examination")


class AnnouncementForm(FlaskForm):
    title = StringField("Title", validators=required(120))
    body = TextAreaField("Details", validators=required(3000))
    kind = SelectField("Type", choices=[("news", "Announcement"), ("event", "Event / activity"),
                                        ("achievement", "Student achievement")])
    audience = SelectField("Who can see it", choices=[
        ("public", "Everyone (public website)"), ("all", "All signed-in users"),
        ("teacher", "Teachers"), ("student", "Students"), ("parent", "Parents")])
    event_date = DateField("Event date (optional)", validators=[Optional()])
    submit = SubmitField("Save")


class AdmissionForm(FlaskForm):
    student_name = StringField("Child's name", validators=required())
    parent_name = StringField("Parent / guardian name", validators=required())
    email = StringField("Email", validators=required(120) + [EMAIL])
    phone = StringField("Phone", validators=[DataRequired(), PHONE])
    class_id = SelectField("Class sought", coerce=int, validators=[NumberRange(min=1, message="Choose a class.")])
    message = TextAreaField("Message (optional)", validators=[Length(max=1000)])
    submit = SubmitField("Send enquiry")


class ContactForm(FlaskForm):
    name = StringField("Name", validators=required())
    email = StringField("Email", validators=required(120) + [EMAIL])
    subject = StringField("Subject", validators=required(120))
    message = TextAreaField("Message", validators=required(2000))
    submit = SubmitField("Send message")


class GalleryForm(FlaskForm):
    caption = StringField("Caption", validators=required(120))
    image = FileField("Photo (JPG, PNG or WEBP, max 3 MB)")
    submit = SubmitField("Upload photo")


class SettingsForm(FlaskForm):
    school_name = StringField("School name", validators=required())
    logo = FileField("New logo (JPG, PNG or WEBP)")
    hero_title = StringField("Homepage headline", validators=required(120))
    hero_text = StringField("Homepage sub-headline", validators=required(250))
    introduction = TextAreaField("School introduction", validators=required(3000))
    principal_name = StringField("Principal's name", validators=required())
    principal_message = TextAreaField("Principal's message", validators=required(3000))
    vision = TextAreaField("Vision", validators=required(1000))
    mission = TextAreaField("Mission", validators=required(1000))
    programs = TextAreaField("Academic programs (one per line, as Title: description)", validators=required(3000))
    address = StringField("Address", validators=required(250))
    phone = StringField("Phone", validators=required(50))
    email = StringField("Email", validators=required(120))
    submit = SubmitField("Save website content")
