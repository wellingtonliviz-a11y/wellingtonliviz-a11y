"""Painel do pastor: alunos, turmas e conteúdo do curso."""
from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from .media import safe_link
from .models import (Lesson, Module, Turma, User, completed_ids, course_outline, percent,
                     progress_by_user, published_lessons)
from .security import admin_required, format_name, generate_password, normalize_email

bp = Blueprint("admin", __name__, url_prefix="/admin")


def _db():
    return current_app.db.session


def _f(name: str, limit: int = 500) -> str:
    return (request.form.get(name) or "").strip()[:limit]


def _int(name: str, default: int = 0) -> int:
    try:
        return int(request.form.get(name, default))
    except (TypeError, ValueError):
        return default


def _turma_id() -> int | None:
    tid = _int("turma_id")
    return tid if tid and _db().get(Turma, tid) else None


# ---------- alunos ----------
@bp.get("/")
@admin_required
def alunos():
    db = _db()
    turmas = list(db.scalars(select(Turma).order_by(Turma.id)))
    filtro = request.args.get("turma", "")
    q = select(User).order_by(User.is_admin.desc(), User.name, User.email)
    if filtro.isdigit():
        q = q.where(User.turma_id == int(filtro))
    elif filtro == "sem":
        q = q.where(User.turma_id.is_(None))
    users = list(db.scalars(q))
    total = len(published_lessons(db))
    done = progress_by_user(db)
    rows = [{"user": u, "done": done.get(u.id, 0), "pct": percent(done.get(u.id, 0), total)} for u in users]
    students = [r for r in rows if not r["user"].is_admin]
    media = round(sum(r["pct"] for r in students) / len(students)) if students else 0
    return render_template("admin/alunos.html", rows=rows, turmas=turmas, filtro=filtro, total=total,
                           media=media, n_students=len(students),
                           n_complete=sum(r["pct"] == 100 for r in students if total))


@bp.post("/alunos/novo")
@admin_required
def novo_aluno():
    db = _db()
    email = normalize_email(request.form.get("email"))
    name = format_name(_f("nome", 255))
    if "@" not in email or not name:
        flash("Informe o nome e um e-mail válido.", "erro")
        return redirect(url_for("admin.alunos"))
    if db.scalar(select(User.id).where(User.email == email)):
        flash(f"Já existe um aluno com o e-mail {email}.", "erro")
        return redirect(url_for("admin.alunos"))
    password = _f("senha", 100) or generate_password()
    db.add(User(email=email, name=name, turma_id=_turma_id(), is_admin=bool(request.form.get("is_admin")),
                password_hash=generate_password_hash(password)))
    db.commit()
    flash(f"{name} cadastrado(a). Login: {email} · Senha: {password}", "senha")
    return redirect(url_for("admin.alunos"))


def _get_user(user_id: int) -> User:
    user = _db().get(User, user_id)
    if user is None:
        abort(404)
    return user


@bp.route("/alunos/<int:user_id>", methods=["GET", "POST"])
@admin_required
def aluno(user_id: int):
    db = _db()
    user = _get_user(user_id)
    if request.method == "POST":
        email = normalize_email(request.form.get("email"))
        if "@" not in email:
            flash("E-mail inválido.", "erro")
            return redirect(url_for("admin.aluno", user_id=user.id))
        user.name = format_name(_f("nome", 255)) or user.name
        user.email = email
        user.turma_id = _turma_id()
        if user.id != g.user.id:   # ninguém tira o próprio acesso sem querer
            user.active = bool(request.form.get("active"))
            user.is_admin = bool(request.form.get("is_admin"))
        try:
            db.commit()
            flash("Dados salvos.", "ok")
        except IntegrityError:
            db.rollback()
            flash("Esse e-mail já é usado por outra pessoa.", "erro")
        return redirect(url_for("admin.aluno", user_id=user.id))
    done = completed_ids(db, user.id)
    lessons = published_lessons(db)
    n = sum(l.id in done for l in lessons)
    return render_template("admin/aluno.html", aluno=user, done_ids=done, modules=course_outline(db),
                           n_done=n, n_total=len(lessons), pct=percent(n, len(lessons)),
                           turmas=list(db.scalars(select(Turma).order_by(Turma.id))))


@bp.post("/alunos/<int:user_id>/senha")
@admin_required
def nova_senha(user_id: int):
    user = _get_user(user_id)
    password = generate_password()
    user.password_hash = generate_password_hash(password)
    _db().commit()
    flash(f"Nova senha de {user.name or user.email}: {password}", "senha")
    return redirect(url_for("admin.aluno", user_id=user.id))


@bp.post("/alunos/<int:user_id>/excluir")
@admin_required
def excluir_aluno(user_id: int):
    user = _get_user(user_id)
    if user.id == g.user.id:
        flash("Você não pode excluir a própria conta.", "erro")
        return redirect(url_for("admin.aluno", user_id=user.id))
    _db().delete(user)
    _db().commit()
    flash("Aluno excluído.", "ok")
    return redirect(url_for("admin.alunos"))


# ---------- turmas ----------
@bp.route("/turmas", methods=["GET", "POST"])
@admin_required
def turmas():
    db = _db()
    if request.method == "POST":
        tid = _int("id")
        t = db.get(Turma, tid) if tid else Turma()
        if t is None:
            abort(404)
        t.nome = _f("nome", 120) or "Turma"
        t.modalidade, t.horario, t.datas = _f("modalidade", 40), _f("horario", 200), _f("datas", 200)
        t.local, t.link_aula = _f("local", 300), safe_link(_f("link_aula"))
        if not tid:
            db.add(t)
        db.commit()
        flash("Turma salva.", "ok")
        return redirect(url_for("admin.turmas"))
    return render_template("admin/turmas.html", turmas=list(db.scalars(select(Turma).order_by(Turma.id))))


@bp.post("/turmas/<int:turma_id>/excluir")
@admin_required
def excluir_turma(turma_id: int):
    t = _db().get(Turma, turma_id)
    if t:
        _db().delete(t)
        _db().commit()
        flash("Turma excluída. Os alunos dela ficaram sem turma.", "ok")
    return redirect(url_for("admin.turmas"))


# ---------- conteúdo ----------
@bp.get("/conteudo")
@admin_required
def conteudo():
    return render_template("admin/conteudo.html", modules=course_outline(_db()))


@bp.post("/modulos")
@admin_required
def salvar_modulo():
    db = _db()
    mid = _int("id")
    m = db.get(Module, mid) if mid else Module()
    if m is None:
        abort(404)
    m.title = _f("titulo", 200) or "Novo módulo"
    m.description = _f("descricao", 2000)
    if mid:
        m.position = _int("posicao", m.position)
    else:
        m.position = (max((x.position for x in course_outline(db)), default=0)) + 1
        db.add(m)
    db.commit()
    flash("Módulo salvo.", "ok")
    return redirect(url_for("admin.conteudo") + f"#modulo-{m.id}")


@bp.post("/modulos/<int:module_id>/excluir")
@admin_required
def excluir_modulo(module_id: int):
    m = _db().get(Module, module_id)
    if m:
        _db().delete(m)
        _db().commit()
        flash("Módulo e aulas dele excluídos.", "ok")
    return redirect(url_for("admin.conteudo"))


@bp.route("/aulas/nova", methods=["GET", "POST"], defaults={"lesson_id": None})
@bp.route("/aulas/<int:lesson_id>", methods=["GET", "POST"])
@admin_required
def aula(lesson_id: int | None):
    db = _db()
    modules = course_outline(db)
    if not modules:
        flash("Crie um módulo antes de adicionar aulas.", "erro")
        return redirect(url_for("admin.conteudo"))
    if lesson_id:
        lesson = db.get(Lesson, lesson_id)
        if lesson is None:
            abort(404)
    else:
        mid = request.args.get("modulo", type=int) or _int("module_id")
        module = db.get(Module, mid) if mid else modules[0]
        module = module or modules[0]
        lesson = Lesson(module_id=module.id, published=True,
                        position=max((l.position for l in module.lessons), default=0) + 1)
    if request.method == "POST":
        mod = db.get(Module, _int("module_id"))
        lesson.module_id = mod.id if mod else lesson.module_id
        lesson.title = _f("titulo", 200) or "Nova aula"
        lesson.summary = _f("resumo", 500)
        lesson.body = (request.form.get("conteudo") or "").strip()[:50000]
        lesson.video_url = safe_link(_f("video_url"))
        lesson.audio_url = safe_link(_f("audio_url"))
        lesson.material_url = safe_link(_f("material_url"))
        lesson.position = _int("posicao", lesson.position or 1)
        lesson.published = bool(request.form.get("publicada"))
        if lesson.id is None:
            db.add(lesson)
        db.commit()
        flash("Aula salva." + ("" if lesson.published else " Ela está como rascunho: os alunos ainda não veem."),
              "ok")
        return redirect(url_for("admin.conteudo") + f"#modulo-{lesson.module_id}")
    return render_template("admin/aula_form.html", lesson=lesson, modules=modules)


@bp.post("/aulas/<int:lesson_id>/publicar")
@admin_required
def publicar(lesson_id: int):
    lesson = _db().get(Lesson, lesson_id)
    if lesson is None:
        abort(404)
    lesson.published = not lesson.published
    _db().commit()
    return redirect(url_for("admin.conteudo") + f"#modulo-{lesson.module_id}")


@bp.post("/aulas/<int:lesson_id>/excluir")
@admin_required
def excluir_aula(lesson_id: int):
    lesson = _db().get(Lesson, lesson_id)
    if lesson:
        mid = lesson.module_id
        _db().delete(lesson)
        _db().commit()
        flash("Aula excluída.", "ok")
        return redirect(url_for("admin.conteudo") + f"#modulo-{mid}")
    return redirect(url_for("admin.conteudo"))
