"""Área do aluno: painel com a porcentagem, aulas e certificado."""
from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, url_for
from sqlalchemy import delete, select

from .media import video_embed
from .models import Lesson, Progress, completed_ids, course_outline, percent, published_lessons
from .security import login_required

bp = Blueprint("portal", __name__)


def _student_view():
    """Módulos com as aulas liberadas, o que o aluno já fez e a porcentagem."""
    db = current_app.db.session
    done = completed_ids(db, g.user.id)
    lessons = published_lessons(db)
    modules = []
    for m in course_outline(db):
        items = [l for l in m.lessons if l.published]
        if not items:
            continue
        n = sum(l.id in done for l in items)
        modules.append({"module": m, "lessons": items, "done": n, "total": len(items),
                        "pct": percent(n, len(items))})
    n_done = sum(l.id in done for l in lessons)
    return {"modules": modules, "done_ids": done, "lessons": lessons, "n_done": n_done,
            "n_total": len(lessons), "pct": percent(n_done, len(lessons))}


@bp.get("/")
def home():
    return redirect(url_for("portal.painel" if g.user else "auth.login"))


@bp.get("/painel")
@login_required
def painel():
    ctx = _student_view()
    ctx["next_lesson"] = next((l for l in ctx["lessons"] if l.id not in ctx["done_ids"]), None)
    ctx["turma"] = g.user.turma
    return render_template("painel.html", **ctx)


def _get_lesson(lesson_id: int) -> Lesson:
    lesson = current_app.db.session.get(Lesson, lesson_id)
    if lesson is None or (not lesson.published and not g.user.is_admin):
        abort(404)
    return lesson


@bp.get("/aula/<int:lesson_id>")
@login_required
def aula(lesson_id: int):
    lesson = _get_lesson(lesson_id)
    ctx = _student_view()
    order = ctx["lessons"]
    idx = next((i for i, l in enumerate(order) if l.id == lesson.id), None)
    prev_l = order[idx - 1] if idx else None
    next_l = order[idx + 1] if idx is not None and idx + 1 < len(order) else None
    return render_template("aula.html", lesson=lesson, embed=video_embed(lesson.video_url),
                           audio_embed=video_embed(lesson.audio_url), prev_lesson=prev_l,
                           next_lesson=next_l, position=(idx + 1) if idx is not None else None,
                           completed=lesson.id in ctx["done_ids"], **ctx)


@bp.post("/aula/<int:lesson_id>/concluir")
@login_required
def concluir(lesson_id: int):
    lesson = _get_lesson(lesson_id)
    db = current_app.db.session
    if db.get(Progress, (g.user.id, lesson.id)) is None:
        db.add(Progress(user_id=g.user.id, lesson_id=lesson.id))
        db.commit()
    ctx = _student_view()
    if ctx["n_total"] and ctx["n_done"] == ctx["n_total"]:
        flash("Parabéns! Você concluiu todas as aulas. Seu certificado já está liberado.", "ok")
    else:
        flash(f"Aula concluída! Você está com {ctx['pct']}% do curso.", "ok")
    return redirect(url_for("portal.aula", lesson_id=lesson.id))


@bp.post("/aula/<int:lesson_id>/desmarcar")
@login_required
def desmarcar(lesson_id: int):
    lesson = _get_lesson(lesson_id)
    db = current_app.db.session
    db.execute(delete(Progress).where(Progress.user_id == g.user.id, Progress.lesson_id == lesson.id))
    db.commit()
    return redirect(url_for("portal.aula", lesson_id=lesson.id))


@bp.get("/certificado")
@login_required
def certificado():
    ctx = _student_view()
    if not ctx["n_total"] or ctx["n_done"] < ctx["n_total"]:
        flash("O certificado é liberado quando você concluir todas as aulas.", "erro")
        return redirect(url_for("portal.painel"))
    db = current_app.db.session
    last = db.scalar(select(Progress.completed_at).where(Progress.user_id == g.user.id)
                     .order_by(Progress.completed_at.desc()).limit(1))
    return render_template("certificado.html", concluded_at=last, **ctx)
