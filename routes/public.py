from flask import Blueprint, render_template, request

from extensions import db
from forms import AdmissionForm, ContactForm
from models import Admission, Announcement, ContactMessage, GalleryImage, SchoolClass
from routes.helpers import done

bp = Blueprint("public", __name__)


def public_items(kind=None):
    query = Announcement.query.filter_by(audience="public")
    if kind:
        query = query.filter_by(kind=kind)
    return query.order_by(Announcement.id.desc())


@bp.route("/")
def home():
    return render_template("public/home.html",
                           news=public_items("news").limit(3).all(),
                           events=public_items("event").limit(3).all(),
                           achievements=public_items("achievement").limit(3).all(),
                           photos=GalleryImage.query.order_by(GalleryImage.id.desc()).limit(6).all())


@bp.route("/news")
def news():
    q = request.args.get("q", "").strip()
    items = [a for a in public_items().all() if q.lower() in (a.title + " " + a.body).lower()]
    return render_template("public/news.html", items=items, q=q)


@bp.route("/gallery")
def gallery():
    return render_template("public/gallery.html",
                           photos=GalleryImage.query.order_by(GalleryImage.id.desc()).all())


@bp.route("/admission", methods=["GET", "POST"])
def admission():
    form = AdmissionForm()
    classes = SchoolClass.query.order_by(SchoolClass.order_no).all()
    form.class_id.choices = [(0, "Choose a class")] + [(c.id, c.name) for c in classes]
    if form.validate_on_submit():
        db.session.add(Admission(
            student_name=form.student_name.data.strip(), parent_name=form.parent_name.data.strip(),
            email=form.email.data.strip(), phone=form.phone.data.strip(),
            class_id=form.class_id.data, message=form.message.data or ""))
        db.session.commit()
        return done("Thank you. Your admission enquiry has been received.", "public.admission")
    return render_template("public/form.html", title="Admission enquiry", form=form)


@bp.route("/contact", methods=["GET", "POST"])
def contact():
    form = ContactForm()
    if form.validate_on_submit():
        db.session.add(ContactMessage(name=form.name.data, email=form.email.data,
                                      subject=form.subject.data, message=form.message.data))
        db.session.commit()
        return done("Thank you. Your message has been sent.", "public.contact")
    return render_template("public/form.html", title="Contact us", form=form, show_contact=True)
