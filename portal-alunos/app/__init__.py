"""Portal do Aluno: conteúdo do curso e progresso de cada aluno."""
import logging

from flask import Flask, g, render_template
from markupsafe import Markup, escape
from sqlalchemy import select
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import generate_password_hash

from .config import load_config
from .models import Database, User


def create_app(overrides: dict | None = None) -> Flask:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = Flask(__name__)
    app.config.update(load_config())
    if overrides:
        app.config.update(overrides)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    app.db = Database(app.config["DATABASE_URL"])

    from . import admin, auth, portal
    from .security import check_csrf, csrf_token, load_current_user

    app.register_blueprint(auth.bp)
    app.register_blueprint(portal.bp)
    app.register_blueprint(admin.bp)

    app.before_request(load_current_user)
    app.before_request(check_csrf)

    @app.teardown_appcontext
    def remove_session(_exc=None):
        app.db.session.remove()

    @app.context_processor
    def inject():
        cfg = app.config
        return {"csrf_token": csrf_token, "course_name": cfg["COURSE_NAME"],
                "course_tagline": cfg["COURSE_TAGLINE"], "teacher_name": cfg["TEACHER_NAME"],
                "teacher_title": cfg["TEACHER_TITLE"], "cert_hours": cfg["CERT_HOURS"], "support_whatsapp": cfg["SUPPORT_WHATSAPP"],
                "user": g.get("user")}

    @app.template_filter("paragraphs")
    def paragraphs(text: str) -> Markup:
        blocks = [b.strip() for b in (text or "").replace("\r\n", "\n").split("\n\n") if b.strip()]
        return Markup("".join(f"<p>{escape(b)}</p>".replace("\n", "<br>") for b in blocks))

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return resp

    @app.errorhandler(400)
    @app.errorhandler(404)
    def error_page(err):
        return render_template("erro.html", error=err), err.code

    @app.get("/saude")
    def health():
        return {"ok": True}

    with app.app_context():
        from .seed import seed
        seed(app.db.session)
        _bootstrap_admins(app)
    app.db.session.remove()
    # com gunicorn --preload cada processo abre as próprias conexões
    app.db.engine.dispose()
    return app


def _bootstrap_admins(app: Flask) -> None:
    """Cria a conta do pastor (ADMIN_EMAILS) no primeiro start, com ADMIN_INITIAL_PASSWORD."""
    password = app.config["ADMIN_INITIAL_PASSWORD"]
    db = app.db.session
    for email in app.config["ADMIN_EMAILS"]:
        user = db.scalar(select(User).where(User.email == email))
        if user is None and password:
            db.add(User(email=email, name="Administrador", is_admin=True,
                        password_hash=generate_password_hash(password)))
            logging.getLogger(__name__).info("Conta de administrador criada: %s", email)
        elif user is not None and not user.is_admin:
            user.is_admin = True
    db.commit()
