"""Entrar, sair e trocar a própria senha."""
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for
from sqlalchemy import select
from werkzeug.security import check_password_hash, generate_password_hash

from .models import Module, User, utcnow
from .security import login_limiter, login_required, login_user, logout_user, normalize_email

bp = Blueprint("auth", __name__)


def _safe_next(target: str | None) -> str:
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("portal.painel")


@bp.route("/entrar", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("portal.painel"))
    email = ""
    if request.method == "POST":
        email = normalize_email(request.form.get("email"))
        password = request.form.get("senha", "")
        if not login_limiter.allow(request.remote_addr or "?"):
            flash("Muitas tentativas. Espere alguns minutos e tente de novo.", "erro")
        else:
            db = current_app.db.session
            user = db.scalar(select(User).where(User.email == email))
            if user and user.active and check_password_hash(user.password_hash, password):
                user.last_login_at = utcnow()
                db.commit()
                login_user(user)
                return redirect(_safe_next(request.args.get("next")))
            flash("E-mail ou senha incorretos.", "erro")
    pillars = current_app.db.session.scalars(select(Module.title).order_by(Module.position, Module.id))
    return render_template("entrar.html", email=email, pillars=list(pillars))


@bp.post("/sair")
def logout():
    logout_user()
    return redirect(url_for("auth.login"))


@bp.route("/conta", methods=["GET", "POST"])
@login_required
def conta():
    if request.method == "POST":
        atual, nova, conf = (request.form.get(k, "") for k in ("atual", "nova", "confirmar"))
        if not check_password_hash(g.user.password_hash, atual):
            flash("A senha atual está incorreta.", "erro")
        elif len(nova) < 6:
            flash("A nova senha precisa ter pelo menos 6 caracteres.", "erro")
        elif nova != conf:
            flash("A confirmação não confere com a nova senha.", "erro")
        else:
            g.user.password_hash = generate_password_hash(nova)
            current_app.db.session.commit()
            login_user(g.user)
            flash("Senha alterada.", "ok")
            return redirect(url_for("auth.conta"))
    return render_template("conta.html")
