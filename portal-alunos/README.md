# Portal do Aluno — Aprendizagem de Alta Performance

Portal onde os alunos do curso do Fernando Gasparetto entram com login e senha, assistem às aulas
e acompanham **a porcentagem do curso que já concluíram**. Quando chegam a 100%, o certificado é liberado.

## O que o aluno vê
- **Meu curso**: anel com a % total, aulas feitas (ex.: 7 de 9), botão "Continuar" na próxima aula,
  dados da turma (horário, datas, local e botão da aula ao vivo no Google Meet) e a % de cada módulo.
- **Aula**: vídeo embutido (YouTube, Vimeo ou Google Drive), texto, links da apostila e do áudio de apoio,
  botão **"Marcar aula como concluída"** e navegação para a anterior/próxima.
- **Certificado**: liberado com 100%, com carga horária (`CERT_HOURS`, padrão 6h) para atividade
  complementar e um código de validação; a faculdade confere em `/validar` sem precisar de login.
- **Minha conta**: trocar a senha.

## O que o pastor (administrador) faz
- **Alunos**: cadastra cada aluno (a senha pode ser gerada automaticamente), coloca na turma,
  vê o progresso de todos, gera nova senha, bloqueia ou exclui.
- **Conteúdo**: cria/edita módulos e aulas. Aulas em *rascunho* não aparecem nem contam na porcentagem.
- **Turmas**: edita horário, datas, local e o link da aula ao vivo.

Ao iniciar pela primeira vez o sistema já cria os 5 módulos do curso (Leitura Avançada, Estratégias de Estudo,
Memorização, Programação Neurolinguística e Gestão de Tempo), uma aula em rascunho
em cada um, e as turmas 1 (presencial) e 2 (online).

## Rodar no computador
```bash
cd portal-alunos
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env   # coloque seu e-mail em ADMIN_EMAILS e uma senha em ADMIN_INITIAL_PASSWORD
flask --app wsgi run
pytest                 # testes
```

## Publicar no Render
New > Blueprint > este repositório > `portal-alunos/render.yaml`. Preencha `ADMIN_EMAILS`,
`ADMIN_INITIAL_PASSWORD` e `APP_URL`, entre com esse e-mail e troque a senha em "Minha conta".
