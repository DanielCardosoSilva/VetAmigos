
# 🐾 VetAmigos

Sistema de gestão de clínica veterinária desenvolvido em Python, com interface gráfica e aplicação web Flask.

Projeto desenvolvido no âmbito do Curso de Python do IEFP.

## Sobre o projeto

O VetAmigos tem como objetivo apoiar a gestão de uma clínica veterinária, incluindo clientes, animais, consultas e outras operações clínicas.

O projeto inclui:

- Aplicação Python com interface de linha de comandos (CLI).
- Interface gráfica desenvolvida com Tkinter.
- Aplicação web desenvolvida com Flask.
- API REST para gestão de animais.
- Autenticação de utilizadores.
- Agendamento de consultas.
- Interface web responsiva com Bootstrap 5.

## Tecnologias utilizadas

### Backend
- Python
- Flask
- Flask-SQLAlchemy
- SQLite
- Flask-Login
- Flask-WTF
- WTForms
- Werkzeug

### Frontend
- HTML5
- CSS3
- Bootstrap 5
- Bootstrap Icons
- Jinja2
- JavaScript

### Segurança
- Hash de palavras-passe
- Autenticação com Flask-Login
- Proteção de rotas
- Proteção CSRF
- bcrypt, JWT e pyotp nos módulos de segurança da aplicação Python

### Controlo de versões
- Git
- GitHub

## Funcionalidades da aplicação web

### Autenticação

O VetAmigos permite:

- Registar utilizadores.
- Iniciar sessão.
- Terminar sessão.
- Manter a sessão iniciada.
- Consultar o perfil.
- Proteger páginas e endpoints da API.

### API REST de animais

| Método | Endpoint | Funcionalidade |
|--------|----------|----------------|
| GET | `/api/animais` | Listar animais ativos |
| GET | `/api/animais/<id>` | Consultar um animal |
| POST | `/api/animais` | Registar um animal |
| PUT | `/api/animais/<id>` | Atualizar um animal |
| DELETE | `/api/animais/<id>` | Arquivar um animal |

O arquivo lógico permite manter o histórico clínico dos animais.

Os endpoints exigem autenticação. Os pedidos que modificam dados também exigem proteção CSRF.

### Agendamento de consultas

- Seleção de um animal registado e ativo.
- Identificação automática do tutor.
- Seleção da data e hora.
- Registo do motivo da consulta.
- Validação de datas futuras.
- Gravação no SQLite.
- Proteção com Flask-Login e Flask-WTF.

### Ficha de detalhe dos animais

A interface utiliza Bootstrap 5 e Jinja2, com três separadores:

**Dados Gerais**
- Nome
- Espécie
- Raça
- Data de nascimento
- Peso
- Estado ativo/inativo
- Fotografia, quando disponível

**Consultas**
- Histórico de consultas
- Data e hora
- Estado
- Motivo
- Veterinário, quando disponível

**Proprietário**
- Nome
- Telefone
- Email
- NIF
- Endereço, quando disponível

A interface adapta-se a computadores, tablets e telemóveis.

## Estrutura principal do projeto

```text
VetAmigos/
├── src/
│   ├── controllers/
│   ├── models/
│   ├── repositories/
│   ├── services/
│   └── views/
├── templates/
│   ├── animais/
│   ├── auth/
│   ├── consultas/
│   ├── macros/
│   └── partials/
├── scripts/
├── tests/
├── app.py
├── animal_pages.py
├── api_animais.py
├── extensions.py
├── forms.py
├── models.py
├── main.py
├── main_gui.py
├── requirements.txt
├── .env.example
└── README.md
```

## Instalação da aplicação web

### 1. Clonar o repositório

```bash
git clone https://github.com/DanielCardosoSilva/VetAmigos.git
cd VetAmigos
```

É necessário ter Python e Git instalados.

### 2. Criar um ambiente virtual

No Windows PowerShell:

```powershell
python -m venv .venv
```

### 3. Instalar as dependências

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 4. Configurar as variáveis de ambiente

Criar o ficheiro `.env` a partir do exemplo:

```powershell
Copy-Item .env.example .env
```

Gerar uma chave secreta aleatória:

```powershell
$chave = python -c "import secrets; print(secrets.token_urlsafe(32))"
Set-Content -Path .env -Value "VETAMIGOS_FLASK_SECRET=$chave"
```

**Importante:** nunca publicar o ficheiro `.env` no GitHub.

### 5. Preparar a base de dados

A aplicação cria automaticamente as tabelas em falta quando é inicializada.

Para atualizar bases de dados web anteriores à implementação do agendamento:

```powershell
.\.venv\Scripts\python.exe scripts/migrar_consultas.py
```

Este comando acrescenta a coluna `motivo` à tabela `consulta`, se necessário, sem eliminar os registos existentes.

### 6. Iniciar o servidor Flask

```powershell
.\.venv\Scripts\python.exe app.py
```

Aceder a:

http://127.0.0.1:5000

Na primeira utilização, abrir:

http://127.0.0.1:5000/registo

Criar uma conta e iniciar sessão.

## Páginas da aplicação web

| Página | Endereço |
|--------|----------|
| Página inicial | `/` |
| Registo | `/registo` |
| Login | `/login` |
| Perfil | `/perfil` |
| Lista de animais | `/animais` |
| Detalhe de animal | `/animais/<id>` |
| Agendar consulta | `/consultas/novo` |

O logout utiliza um pedido POST protegido por CSRF.

## Aplicações Python

O projeto também contém as aplicações Python anteriores à interface web.

### Interface de linha de comandos

```powershell
python main.py
```

### Interface gráfica Tkinter

```powershell
python main_gui.py
```

Estas aplicações podem utilizar configurações e dados diferentes dos da aplicação Flask.

## Testes

O projeto contém uma pasta `tests/`.

Para executar testes automatizados com pytest, quando disponível:

```powershell
python -m pytest
```

Foram também realizados testes de integração da aplicação web, incluindo:

- Proteção de páginas com Flask-Login.
- Proteção da API contra acessos anónimos.
- Atualização de animais.
- Abertura do formulário de consultas.
- Agendamento e gravação no SQLite.
- Validação CSRF.
- Instalação das dependências num ambiente virtual limpo.

## Notas importantes

- A base de dados SQLite da aplicação web é independente da utilizada pelas aplicações CLI/Tkinter, salvo configuração específica.
- Os ficheiros locais de bases de dados não devem ser incluídos no repositório.
- A chave Flask deve ser configurada individualmente por cada instalação.
- A aplicação Flask utiliza o servidor de desenvolvimento, não destinado a produção.
- Campos ainda não existentes nos modelos são apresentados na interface como informação não registada.

## Equipa

Projeto VetAmigos desenvolvido em grupo:

- Daniel Silva
- Alexandre Petarli
- David Branco
- Regina Silva

## Contexto académico

Projeto desenvolvido no âmbito do Curso de Python do IEFP, incluindo exercícios da UFCD 10789 — Programação Web com Flask.

A plataforma continua em desenvolvimento e poderá receber novas funcionalidades e melhorias.
git add README.md
git commit -m "docs: consolidar documentacao CLI Tkinter e Flask"
git push -u origin docs/atualizar-readme