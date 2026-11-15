"""Conteúdo inicial do curso (tirado do cartaz). O pastor edita tudo depois no painel."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Lesson, Module, Turma

MODULES = [
    ("Leitura Avançada",
     "Como fazer um registro excelente de informações, lendo com velocidade e dinamismo, com atenção e "
     "percepção, corrigindo vícios (maus hábitos) de leitura."),
    ("Estratégias de Estudo",
     "Métodos aplicados ao processo de elaboração da informação: como buscar a compreensão total e a "
     "fixação de conhecimentos com entendimento a partir do mapeamento de ideias."),
    ("Memorização",
     "Terceiro passo no processo cognitivo: como administrar conteúdos em nossa \"HD natural\", preservando "
     "informações previamente registradas e estudadas, com o uso de técnicas mnemônicas."),
    ("Programação Neurolinguística",
     "Base de aplicação e busca por resultados: os estudos da PNL aplicados ao aprendizado."),
    ("Gestão de Tempo",
     "Base de aplicação e busca por resultados: organizar o tempo para aprender mais em menos tempo."),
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
            m.lessons.append(Lesson(title=f"{title}: aula 1", position=1, published=False))
            db.add(m)
    if db.scalar(select(Turma.id).limit(1)) is None:
        db.add_all(Turma(**t) for t in TURMAS)
    db.commit()
