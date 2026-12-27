# Sri Chaitanya Vidya Niketan: School Management Website

Flask, SQLite, SQLAlchemy, Flask-Login, Flask-WTF, Bootstrap 5.

## Run it (Python 3.10 or newer)

    python -m venv venv
    venv\Scripts\activate          # Windows
    source venv/bin/activate       # Mac / Linux
    pip install -r requirements.txt
    python -m pytest -q            # check that everything works
    python app.py                  # open http://127.0.0.1:5000

On first run, `python app.py` creates the admin login **admin / Admin@12345**, and you must change
the password at first sign-in. It is not created when `APP_ENV=production`; there, use
`flask --app app create-admin`.

To try it with sample accounts run `flask --app app seed-demo`
on an empty database (before the first `python app.py`). It prints a random password for the users admin, teacher, student and parent.
Delete `instance/school.db` before real use.

Bootstrap and the icons load from a CDN, so the browser needs an internet connection.

## First-time setup (as admin)

Classes LKG, UKG and 1 to 10 are created automatically.

1. **Website content**: logo, principal's message, address and so on.
2. **Teachers**: add staff.
3. **Sections**: add sections to each class and choose the class teacher.
4. **Subjects**: add subjects to each class.
5. **Marks allocation**: choose which teacher handles each subject in each section.
6. **Parents**, then **Students**: create accounts and link each child to a parent.
7. **Timetable** and **Examinations**.
8. After marks are entered, edit the examination and tick **Publish results**.

## Who can do what

| Task | Admin | Class teacher | Allocated subject teacher | Other teacher |
|---|---|---|---|---|
| Mark attendance | Yes | Own section | No | No |
| Post marks | All | All subjects in own section | Allocated subject and section | No |
| See parent contact details | Yes | Own section | No | No |

Teachers cannot change marks once results are published. Students and parents see only their own
records, and only published results. Parent self-registrations stay inactive until the admin approves them.
Student and teacher accounts are created by the admin.

## Files

| File | Purpose |
|---|---|
| `app.py` | Creates the app, error pages, security headers, command-line tools |
| `config.py` | Settings and secret key handling |
| `extensions.py` | Database, login and CSRF objects |
| `forms.py` | All forms and input validation |
| `seed.py` | Optional demo data |
| `models/people.py` | User, Teacher, Parent, Student |
| `models/academic.py` | Class, Section, Subject, TeachingAssignment, Attendance, Examination, Result, Timetable |
| `models/website.py` | SiteSetting, Announcement, Admission, ContactMessage, GalleryImage |
| `routes/public.py` | Public website, admission and contact forms |
| `routes/auth.py` | Logins, parent registration, password change, logout |
| `routes/admin.py` | Admin dashboard and all management pages |
| `routes/academics.py` | Attendance and marks entry with permission checks |
| `routes/teacher.py`, `student.py`, `parent.py` | Role dashboards |
| `routes/helpers.py` | Role protection, shared pages, image upload checks, grades |
| `templates/` | `base.html`, `macros.html` (reusable form and cards), and pages by area |
| `static/` | Stylesheet, JavaScript, uploaded images |
| `tests/test_app.py` | End-to-end tests for pages, permissions, forms and CSRF |

## Before going live

- Set `APP_ENV=production` and a long random `SECRET_KEY`.
- Serve over HTTPS with a production server, for example `pip install waitress` then
  `waitress-serve --call app:create_app`.
- Back up `instance/school.db` and `static/images/uploads/` regularly.
- The login lockout is held in memory, so it resets on restart and is per server process.
- Not included: fees, password reset by email, page-by-page lists for very large tables,
  and database migrations (add Flask-Migrate before changing models on a live database).
