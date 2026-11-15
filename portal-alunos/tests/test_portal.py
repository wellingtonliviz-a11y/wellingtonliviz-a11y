import re

import pytest
from sqlalchemy import select
from werkzeug.security import generate_password_hash

from app import create_app
from app.media import safe_link, video_embed
from app.models import Lesson, Module, Progress, Turma, User
from app.security import login_limiter

ADMIN = "pastor@igreja.com"


@pytest.fixture
def app(tmp_path):
    login_limiter.reset()
    return create_app({"TESTING": True, "SECRET_KEY": "teste",
                       "DATABASE_URL": f"sqlite:///{tmp_path / 'test.db'}",
                       "ADMIN_EMAILS": [ADMIN], "ADMIN_INITIAL_PASSWORD": "senha-pastor"})


@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client, path="/entrar"):
    html = client.get(path).get_data(as_text=True)
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def login(client, email, password):
    return client.post("/entrar", data={"email": email, "senha": password, "csrf": csrf(client)})


def add_student(app, email="ana@x.com", password="123456", turma=None):
    db = app.db.session
    u = User(email=email, name="Ana Souza", password_hash=generate_password_hash(password), turma_id=turma)
    db.add(u)
    db.commit()
    return u.id


def publish_all(app):
    db = app.db.session
    for l in db.scalars(select(Lesson)):
        l.published = True
    db.commit()
    return [l.id for l in db.scalars(select(Lesson).join(Module).order_by(Module.position, Lesson.position))]


def test_seed_cria_modulos_do_cartaz_e_turmas(app):
    db = app.db.session
    titles = [m.title for m in db.scalars(select(Module).order_by(Module.position))]
    assert titles == ["Leitura Avançada", "Estratégias de Estudo", "Memorização",
                      "Programação Neurolinguística", "Gestão de Tempo"]
    assert db.scalar(select(Lesson).where(Lesson.published.is_(True))) is None  # começa em rascunho
    assert len(list(db.scalars(select(Turma)))) == 2
    assert db.scalar(select(User).where(User.email == ADMIN)).is_admin


def test_precisa_entrar(client):
    assert client.get("/painel").status_code == 302
    assert client.get("/admin/").status_code == 302


def test_login_errado(app, client):
    add_student(app)
    r = login(client, "ana@x.com", "errada")
    assert "incorretos" in r.get_data(as_text=True)


def test_porcentagem_e_certificado(app, client):
    add_student(app)
    ids = publish_all(app)
    login(client, "ana@x.com", "123456")
    html = client.get("/painel").get_data(as_text=True)
    assert "0 de 5" in html and "Leitura Avançada" in html
    assert client.get("/certificado").status_code == 302

    token = csrf(client, f"/aula/{ids[0]}")
    r = client.post(f"/aula/{ids[0]}/concluir", data={"csrf": token}, follow_redirects=True)
    assert "20% do curso" in r.get_data(as_text=True)
    # concluir de novo não conta duas vezes
    client.post(f"/aula/{ids[0]}/concluir", data={"csrf": token})
    assert "1 de 5" in client.get("/painel").get_data(as_text=True)

    for lid in ids[1:]:
        client.post(f"/aula/{lid}/concluir", data={"csrf": token})
    assert "100%" in client.get("/painel").get_data(as_text=True)
    cert = client.get("/certificado").get_data(as_text=True)
    assert "Ana Souza" in cert and "6 horas" in cert
    code = re.search(r"validação: <strong>([A-F0-9-]+)<", cert).group(1)

    # qualquer pessoa (a faculdade) confere o código, sem login
    anon = app.test_client()
    ok = anon.get("/validar", query_string={"codigo": code.lower().replace("-", "")}).get_data(as_text=True)
    assert "Certificado válido" in ok and "Ana Souza" in ok
    bad = anon.get("/validar", query_string={"codigo": "AAAAA-BBBBB"}).get_data(as_text=True)
    assert "Nenhum certificado" in bad

    client.post(f"/aula/{ids[0]}/desmarcar", data={"csrf": token})
    assert "4 de 5" in client.get("/painel").get_data(as_text=True)
    # com o curso incompleto o código deixa de validar
    assert "Nenhum certificado" in anon.get("/validar", query_string={"codigo": code}).get_data(as_text=True)


def test_rascunho_nao_aparece_nem_conta(app, client):
    add_student(app)
    ids = publish_all(app)
    db = app.db.session
    db.get(Lesson, ids[-1]).published = False
    db.commit()
    login(client, "ana@x.com", "123456")
    assert client.get(f"/aula/{ids[-1]}").status_code == 404
    assert "0 de 4" in client.get("/painel").get_data(as_text=True)


def test_aluno_nao_acessa_admin(app, client):
    add_student(app)
    login(client, "ana@x.com", "123456")
    assert client.get("/admin/").status_code == 404


def test_csrf_obrigatorio(app, client):
    add_student(app)
    ids = publish_all(app)
    login(client, "ana@x.com", "123456")
    assert client.post(f"/aula/{ids[0]}/concluir").status_code == 400


def test_admin_cadastra_aluno_e_ve_progresso(app, client):
    login(client, ADMIN, "senha-pastor")
    token = csrf(client, "/admin/")
    r = client.post("/admin/alunos/novo", follow_redirects=True,
                    data={"csrf": token, "nome": "joão da silva", "email": "JOAO@x.com", "turma_id": "2"})
    html = r.get_data(as_text=True)
    m = re.search(r"Senha: (\w+)", html)
    assert m and "João da Silva" in html
    u = app.db.session.scalar(select(User).where(User.email == "joao@x.com"))
    assert u.turma.modalidade == "Online"

    # o aluno entra com a senha gerada
    other = app.test_client()
    assert login(other, "joao@x.com", m.group(1)).status_code == 302
    assert "Turma 2" in other.get("/painel").get_data(as_text=True)

    # e-mail repetido
    r = client.post("/admin/alunos/novo", follow_redirects=True,
                    data={"csrf": token, "nome": "Outro", "email": "joao@x.com"})
    assert "Já existe" in r.get_data(as_text=True)


def test_admin_cria_aula_com_video(app, client):
    login(client, ADMIN, "senha-pastor")
    token = csrf(client, "/admin/conteudo")
    mod = app.db.session.scalar(select(Module).order_by(Module.position))
    client.post("/admin/aulas/nova", data={
        "csrf": token, "module_id": mod.id, "titulo": "Como ler 2x mais rápido", "posicao": "2",
        "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "conteudo": "Parágrafo 1\n\n<b>Parágrafo 2</b>",
        "material_url": "javascript:alert(1)", "publicada": "on"})
    lesson = app.db.session.scalar(select(Lesson).where(Lesson.title == "Como ler 2x mais rápido"))
    assert lesson.published and lesson.material_url == ""
    html = client.get(f"/aula/{lesson.id}").get_data(as_text=True)
    assert "youtube-nocookie.com/embed/dQw4w9WgXcQ" in html
    assert "&lt;b&gt;Parágrafo 2" in html and "<b>" not in html


def test_admin_nova_senha_derruba_sessao(app, client):
    uid = add_student(app)
    student = app.test_client()
    login(student, "ana@x.com", "123456")
    assert student.get("/painel").status_code == 200
    login(client, ADMIN, "senha-pastor")
    client.post(f"/admin/alunos/{uid}/senha", data={"csrf": csrf(client, f"/admin/alunos/{uid}")})
    assert student.get("/painel").status_code == 302


def test_trocar_senha(app, client):
    add_student(app)
    login(client, "ana@x.com", "123456")
    token = csrf(client, "/conta")
    r = client.post("/conta", data={"csrf": token, "atual": "123456", "nova": "nova123", "confirmar": "nova123"},
                    follow_redirects=True)
    assert "Senha alterada" in r.get_data(as_text=True)
    assert login(app.test_client(), "ana@x.com", "nova123").status_code == 302


@pytest.mark.parametrize("url,expected", [
    ("https://youtu.be/dQw4w9WgXcQ", "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?rel=0"),
    ("youtube.com/shorts/dQw4w9WgXcQ", "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?rel=0"),
    ("https://vimeo.com/123456", "https://player.vimeo.com/video/123456"),
    ("https://drive.google.com/file/d/abc_DEF-1/view?usp=sharing", "https://drive.google.com/file/d/abc_DEF-1/preview"),
    ("https://exemplo.com/video.mp4", None),
])
def test_video_embed(url, expected):
    assert video_embed(url) == expected


def test_safe_link():
    assert safe_link("drive.google.com/x") == "https://drive.google.com/x"
    assert safe_link("javascript:alert(1)") == ""
