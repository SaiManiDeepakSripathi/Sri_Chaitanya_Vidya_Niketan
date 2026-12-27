from datetime import datetime

from extensions import db

DEFAULT_SETTINGS = {
    "school_name": "Sri Chaitanya Vidya Niketan",
    "logo": "",
    "hero_title": "Learning today, leading tomorrow",
    "hero_text": "A caring school for children from LKG to Class 10.",
    "introduction": "Sri Chaitanya Vidya Niketan gives every child a strong academic foundation along with values, confidence and curiosity.",
    "principal_name": "Principal",
    "principal_message": "We welcome you to our school family. Together with parents, we help each child grow.",
    "vision": "To nurture responsible, confident and compassionate learners.",
    "mission": "To provide quality education in a safe and encouraging environment.",
    "programs": "Pre-Primary (LKG - UKG): Play-based early learning.\nPrimary (Class 1 - 5): Strong basics in language, maths and science.\nMiddle School (Class 6 - 8): Concept learning, projects and activities.\nHigh School (Class 9 - 10): Focused board examination preparation.",
    "address": "Add the school address in Admin > Website Content",
    "phone": "Add phone number",
    "email": "Add email address",
}


class SiteSetting(db.Model):
    __tablename__ = "site_settings"
    key = db.Column(db.String(40), primary_key=True)
    value = db.Column(db.Text, nullable=False, default="")

    @staticmethod
    def all_values():
        values = dict(DEFAULT_SETTINGS)
        values.update({row.key: row.value for row in SiteSetting.query.all()})
        return values

    @staticmethod
    def save(key, value):
        row = db.session.get(SiteSetting, key)
        if row:
            row.value = value
        else:
            db.session.add(SiteSetting(key=key, value=value))


class Announcement(db.Model):
    __tablename__ = "announcements"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    body = db.Column(db.Text, nullable=False)
    kind = db.Column(db.String(15), nullable=False, default="news")  # news, event, achievement
    audience = db.Column(db.String(10), nullable=False, default="all")
    event_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.now)

    @staticmethod
    def for_role(role):
        """Public items, items for all signed-in users, and items for this role."""
        return (Announcement.query.filter(Announcement.audience.in_(["public", "all", role]))
                .order_by(Announcement.id.desc()).all())


class Admission(db.Model):
    __tablename__ = "admissions"
    id = db.Column(db.Integer, primary_key=True)
    student_name = db.Column(db.String(100), nullable=False)
    parent_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"))
    message = db.Column(db.Text, default="")
    status = db.Column(db.String(15), nullable=False, default="New")
    created_at = db.Column(db.DateTime, default=datetime.now)
    school_class = db.relationship("SchoolClass")


class ContactMessage(db.Model):
    __tablename__ = "contact_messages"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    subject = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)


class GalleryImage(db.Model):
    __tablename__ = "gallery_images"
    id = db.Column(db.Integer, primary_key=True)
    caption = db.Column(db.String(120), nullable=False)
    filename = db.Column(db.String(80), nullable=False)
