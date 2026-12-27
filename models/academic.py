from extensions import db

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
CLASS_NAMES = ["LKG", "UKG"] + [f"Class {n}" for n in range(1, 11)]


class SchoolClass(db.Model):
    __tablename__ = "classes"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), unique=True, nullable=False)
    order_no = db.Column(db.Integer, nullable=False, default=0)

    @staticmethod
    def create_defaults():
        if not SchoolClass.query.count():
            for number, name in enumerate(CLASS_NAMES):
                db.session.add(SchoolClass(name=name, order_no=number))
            db.session.commit()


class Section(db.Model):
    __tablename__ = "sections"
    __table_args__ = (db.UniqueConstraint("class_id", "name"),)
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    name = db.Column(db.String(10), nullable=False)
    class_teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id"))
    school_class = db.relationship("SchoolClass", backref="sections")
    class_teacher = db.relationship("Teacher")

    @property
    def label(self):
        return f"{self.school_class.name} - {self.name}"


class Subject(db.Model):
    __tablename__ = "subjects"
    __table_args__ = (db.UniqueConstraint("class_id", "name"),)
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    name = db.Column(db.String(50), nullable=False)
    school_class = db.relationship("SchoolClass", backref="subjects")


class TeachingAssignment(db.Model):
    """Admin allocation: this teacher may post marks for this subject in this section."""
    __tablename__ = "teaching_assignments"
    __table_args__ = (db.UniqueConstraint("section_id", "subject_id"),)
    id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(db.Integer, db.ForeignKey("sections.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id"), nullable=False)
    section = db.relationship("Section")
    subject = db.relationship("Subject")
    teacher = db.relationship("Teacher")


class Attendance(db.Model):
    __tablename__ = "attendance"
    __table_args__ = (db.UniqueConstraint("student_id", "date"),)
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    section_id = db.Column(db.Integer, db.ForeignKey("sections.id"))
    date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(10), nullable=False)  # Present, Absent, Late
    marked_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))


class Examination(db.Model):
    __tablename__ = "examinations"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    exam_date = db.Column(db.Date, nullable=False)
    max_marks = db.Column(db.Integer, nullable=False, default=100)
    published = db.Column(db.Boolean, nullable=False, default=False)
    school_class = db.relationship("SchoolClass")


class Result(db.Model):
    __tablename__ = "results"
    __table_args__ = (db.UniqueConstraint("exam_id", "student_id", "subject_id"),)
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=False)
    marks = db.Column(db.Float, nullable=False)
    entered_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    exam = db.relationship("Examination")
    subject = db.relationship("Subject")


class Timetable(db.Model):
    __tablename__ = "timetable"
    __table_args__ = (db.UniqueConstraint("section_id", "day", "period"),)
    id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(db.Integer, db.ForeignKey("sections.id"), nullable=False)
    day = db.Column(db.Integer, nullable=False)  # 0 = Monday
    period = db.Column(db.Integer, nullable=False)
    start_time = db.Column(db.String(5), nullable=False)
    end_time = db.Column(db.String(5), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id"))
    section = db.relationship("Section")
    subject = db.relationship("Subject")
    teacher = db.relationship("Teacher")

    @property
    def day_name(self):
        return DAYS[self.day]
