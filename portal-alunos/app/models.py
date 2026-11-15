"""Tabelas: alunos, turmas, módulos, aulas e progresso."""
from datetime import datetime, timezone

from sqlalchemy import (Boolean, DateTime, ForeignKey, Integer, String, Text, create_engine, event,
                        func, select)
from sqlalchemy.orm import (DeclarativeBase, Mapped, Session, mapped_column, relationship, scoped_session,
                            sessionmaker)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Turma(Base):
    __tablename__ = "turmas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    modalidade: Mapped[str] = mapped_column(String(40), default="")   # Presencial | Online
    horario: Mapped[str] = mapped_column(String(200), default="")
    datas: Mapped[str] = mapped_column(String(200), default="")
    local: Mapped[str] = mapped_column(String(300), default="")
    link_aula: Mapped[str] = mapped_column(String(500), default="")   # Google Meet, por exemplo


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    turma_id: Mapped[int | None] = mapped_column(ForeignKey("turmas.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    turma: Mapped[Turma | None] = relationship()


class Module(Base):
    __tablename__ = "modules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    position: Mapped[int] = mapped_column(Integer, default=0)

    lessons: Mapped[list["Lesson"]] = relationship(back_populates="module", cascade="all, delete-orphan",
                                                   order_by="Lesson.position, Lesson.id")


class Lesson(Base):
    __tablename__ = "lessons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("modules.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(String(500), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    video_url: Mapped[str] = mapped_column(String(500), default="")
    audio_url: Mapped[str] = mapped_column(String(500), default="")
    material_url: Mapped[str] = mapped_column(String(500), default="")
    position: Mapped[int] = mapped_column(Integer, default=0)
    published: Mapped[bool] = mapped_column(Boolean, default=False)

    module: Mapped[Module] = relationship(back_populates="lessons")


class Progress(Base):
    __tablename__ = "progress"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Database:
    def __init__(self, url: str):
        kwargs = {"pool_pre_ping": True}
        if url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        self.engine = create_engine(url, **kwargs)
        if url.startswith("sqlite"):
            @event.listens_for(self.engine, "connect")
            def _fk_on(conn, _rec):
                conn.execute("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(self.engine)
        self.session = scoped_session(sessionmaker(bind=self.engine, expire_on_commit=False))


# ---------- ordem do curso e porcentagem ----------
def course_outline(db: Session) -> list[Module]:
    return list(db.scalars(select(Module).order_by(Module.position, Module.id)))


def published_lessons(db: Session) -> list[Lesson]:
    """Todas as aulas liberadas, na ordem do curso."""
    return list(db.scalars(
        select(Lesson).join(Module).where(Lesson.published.is_(True))
        .order_by(Module.position, Module.id, Lesson.position, Lesson.id)))


def completed_ids(db: Session, user_id: int) -> set[int]:
    return set(db.scalars(select(Progress.lesson_id).where(Progress.user_id == user_id)))


def percent(done: int, total: int) -> int:
    return round(100 * done / total) if total else 0


def progress_by_user(db: Session) -> dict[int, int]:
    """Quantas aulas liberadas cada aluno concluiu."""
    rows = db.execute(
        select(Progress.user_id, func.count()).join(Lesson, Lesson.id == Progress.lesson_id)
        .where(Lesson.published.is_(True)).group_by(Progress.user_id))
    return {uid: n for uid, n in rows}
