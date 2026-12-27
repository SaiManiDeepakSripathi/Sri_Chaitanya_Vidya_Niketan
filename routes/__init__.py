from routes import academics, admin, auth, parent, public, student, teacher


def register_blueprints(app):
    for module in (public, auth, admin, academics, teacher, student, parent):
        app.register_blueprint(module.bp)
