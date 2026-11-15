"""Conteúdo inicial do curso (tirado do cartaz). O pastor edita tudo depois no painel."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Lesson, Module, Turma

MODULES = [
    ("Leitura Dinâmica", "Técnicas para ler mais rápido sem perder a compreensão."),
    ("Memorização Avançada", "Como guardar e lembrar informações com mais facilidade."),
    ("Técnicas de Estudo", "Métodos práticos para estudar de forma inteligente."),
    ("Foco e Concentração", "Como manter a atenção e evitar distrações."),
    ("Mais Informação em Menos Tempo", "Juntando tudo: aprender mais com menos esforço."),
]

TURMAS = [
    dict(nome="Turma 1", modalidade="Presencial", horario="Segundas-feiras das 19h às 22h",
         datas="23/11 e 30/11", local="Local a ser informado"),
    dict(nome="Turma 2", modalidade="Online", horario="Quartas-feiras das 20h às 22h",
         datas="18/11, 25/11 e 02/12", local="Aulas ao vivo pelo Google Meet"),
]


def seed(db: Session) -> None:
    if db.scalar(select(Module.id).limit(1)) is None:
        for i, (title, desc) in enumerate(MODULES, start=1):
            m = Module(title=title, description=desc, position=i)
            m.lessons.append(Lesson(title=f"{title}: aula 1", summary=desc, position=1, published=False))
            db.add(m)
    if db.scalar(select(Turma.id).limit(1)) is None:
        db.add_all(Turma(**t) for t in TURMAS)
    db.commit()
