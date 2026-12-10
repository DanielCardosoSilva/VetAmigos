# 🐾 VetAmigos

**Sistema de gestão de clínica veterinária**, desenvolvido em Python no âmbito do Curso de Python do IEFP. O projeto reúne uma aplicação de linha de comandos (CLI), uma interface gráfica Tkinter e uma aplicação web Flask.

## Sobre o projeto

O VetAmigos apoia tarefas administrativas e clínicas, incluindo o registo de clientes e animais, gestão de consultas e histórico, funcionários, vacinas, medicamentos, faturação e relatórios. As funcionalidades disponíveis variam entre as interfaces CLI, Tkinter e web.

### Interfaces disponíveis

| Interface | Entrada | Finalidade |
| --- | --- | --- |
| Linha de comandos | `main.py` | Gestão da clínica por menus de terminal |
| Aplicação gráfica | `main_gui.py` | Gestão da clínica com interface Tkinter |
| Aplicação web | `app.py` | Autenticação, gestão e consulta de animais, agendamento de consultas e API REST |

## Tecnologias

- **Backend:** Python, Flask, Flask-SQLAlchemy, SQLite, Flask-Login, Flask-WTF, WTForms e Werkzeug.
- **Frontend web:** HTML5, CSS3, Jinja2, Bootstrap 5, Bootstrap Icons e JavaScript.
- **Interface desktop:** Tkinter.
- **Segurança:** bcrypt, PyJWT, pyotp (TOTP/MFA), controlo de acessos por perfil (RBAC) e proteção CSRF na aplicação web.
- **Testes e colaboração:** unittest, pytest, Git e GitHub.

## Funcionalidades

### Aplicações CLI e Tkinter

- Registo e autenticação de funcionários com diferentes perfis.
- Gestão de clientes, animais, consultas, vacinação, medicamentos, receitas e faturação.
- Relatórios e indicadores administrativos/financeiros.
- Proteção de operações por permissões de acesso (RBAC).
- Autenticação multifator (MFA/TOTP) para o perfil de Proprietário.
- Emissão, validação e revogação de tokens JWT durante as sessões protegidas.

### Aplicação web Flask

- Registo, login, logout e perfil do utilizador.
- Listagem e ficha de detalhe de animais, com dados gerais, consultas e informações do proprietário.
- API REST para consulta, registo, atualização e arquivo lógico de animais.
- Agendamento de consultas com validação da data, seleção do animal e registo do motivo.
- Interface responsiva com Bootstrap 5.
- Proteção de páginas e API por autenticação; proteção CSRF nas operações aplicáveis.

### API REST de animais

| Método | Endpoint | Operação |
| --- | --- | --- |
| `GET` | `/api/animais` | Listar animais ativos |
| `GET` | `/api/animais/<id>` | Consultar um animal |
| `POST` | `/api/animais` | Registar um animal |
| `PUT` | `/api/animais/<id>` | Atualizar um animal |
| `DELETE` | `/api/animais/<id>` | Arquivar um animal sem eliminar o histórico |

Os endpoints exigem autenticação. Os pedidos de modificação de dados estão sujeitos às proteções de segurança configuradas na aplicação, incluindo CSRF.

### Páginas web principais

| Página | Rota |
| --- | --- |
| Página inicial | `/` |
| Registo | `/registo` |
| Login | `/login` |
| Perfil | `/perfil` |
| Animais | `/animais` |
| Ficha de um animal | `/animais/<id>` |
| Agendar consulta | `/consultas/novo` |

O logout web utiliza um pedido `POST` protegido por CSRF.

## Arquitetura e organização

A aplicação Python organiza a lógica em **modelos, vistas, controladores, serviços e repositórios**, separando a interface, as regras de negócio e a persistência de dados.

```text
VetAmigos/
├── db/                     # Base de dados da aplicação Python
├── docs/
│   └── uml/                # Diagramas UML editáveis e exportados
├── scripts/                 # Scripts de apoio e migração
├── src/
│   ├── controllers/         # Controladores da aplicação Python
│   ├── models/              # Modelos de domínio
│   ├── repositories/        # Acesso aos dados
│   ├── services/            # Regras de negócio, autenticação e JWT
│   ├── views/               # Vistas CLI e Tkinter
│   ├── rbac.py              # Matriz de permissões e decoradores
│   └── seguranca_controllers.py
├── templates/               # Templates Jinja2 da aplicação web
├── tests/                   # Testes automatizados
├── app.py                   # Entrada Flask
├── main.py                  # Entrada CLI
├── main_gui.py              # Entrada Tkinter
├── api_animais.py           # Endpoints REST de animais
├── requirements.txt
├── .env.example
└── README.md
```

A aplicação web pode utilizar uma base de dados SQLite distinta da utilizada pelas aplicações CLI e Tkinter.

## Segurança e autenticação — Sessão 8

### Aplicações Python (CLI/Tkinter)

- **Palavras-passe:** armazenamento com `bcrypt.hashpw()` e salt gerado por `bcrypt.gensalt(rounds=12)`; verificação com `bcrypt.checkpw()`.
- **Sessões JWT:** tokens assinados com `HS256`, com dados de identificação, perfil, instante de emissão e expiração. A duração padrão configurada é de **8 horas** (`VETAMIGOS_EXPIRY_HOURS=8`).
- **Segredos:** a assinatura dos JWT utiliza `VETAMIGOS_SECRET`, fornecida pelo ambiente, nunca embutida no código-fonte.
- **MFA:** confirmação TOTP para Proprietários antes da emissão de um JWT autorizado para esse perfil.
- **RBAC:** `src/rbac.py` implementa `@require_tipo()` e a matriz de permissões. `src/seguranca_controllers.py` verifica o token e as permissões antes das operações dos controladores protegidos.
- **Logout:** revogação do JWT no encerramento da sessão. A lista de revogação atual é mantida em memória do processo, não constituindo um armazenamento persistente entre reinícios.

Entre outras regras, **gestão de funcionários** e **relatórios** estão reservados ao perfil `Proprietario` no controlo de acesso das aplicações Python.

> A aplicação web utiliza autenticação com Flask-Login e proteção CSRF; não se deve confundir a sessão web com o JWT utilizado pelos controladores das aplicações Python.

## Instalação

### 1. Clonar o repositório

```powershell
git clone https://github.com/DanielCardosoSilva/VetAmigos.git
cd VetAmigos
```

É necessário ter **Python** e **Git** instalados.

### 2. Criar e preparar o ambiente virtual (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Configurar o `.env`

```powershell
Copy-Item .env.example .env
```

Abre o ficheiro `.env` e preenche, com valores **diferentes e aleatórios**, as variáveis:

```dotenv
VETAMIGOS_FLASK_SECRET=<chave-aleatoria-para-o-Flask>
VETAMIGOS_SECRET=<chave-aleatoria-para-o-JWT>
VETAMIGOS_EXPIRY_HOURS=8
```

As duas chaves devem ter pelo menos 32 bytes. Para gerar cada valor, executa este comando **duas vezes**, usando um resultado para cada variável:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

**Não substituas todo o conteúdo de `.env` com `Set-Content` depois de o copiares**, porque isso eliminaria outras configurações. O `.env` contém segredos locais e está excluído do Git; só o `.env.example` deve ser partilhado.

### 4. Preparar a base de dados

As aplicações inicializam as tabelas necessárias quando são executadas. Para uma base de dados web antiga, pode ser necessário aplicar a migração de consultas:

```powershell
.\.venv\Scripts\python.exe scripts/migrar_consultas.py
```

Esta migração acrescenta o campo `motivo` à tabela de consultas, quando necessário, sem eliminar os registos existentes.

## Executar a aplicação

### Web — Flask

```powershell
.\.venv\Scripts\python.exe app.py
```

Abrir **http://127.0.0.1:5000**. Na primeira utilização, aceder a **http://127.0.0.1:5000/registo** para criar uma conta.

### CLI — Terminal

```powershell
.\.venv\Scripts\python.exe main.py
```

### Tkinter — Interface gráfica

```powershell
.\.venv\Scripts\python.exe main_gui.py
```

As três interfaces não partilham necessariamente a mesma base de dados nem o mesmo mecanismo de autenticação.

## Testes automatizados

Executar, a partir da raiz do repositório:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -q
.\.venv\Scripts\python.exe -m pytest -q
```

**Última validação comunicada pela equipa (10/12/2026):**

| Ferramenta | Resultado |
| --- | --- |
| `unittest` | **117 testes aprovados** |
| `pytest` | **122 testes aprovados e 26 subtests aprovados** |

A suite inclui testes de API e aplicação web, validação de permissões, JWT, MFA e RBAC. Os ficheiros específicos das últimas tarefas incluem `tests/test_sessao8_jwt.py` e `tests/test_rbac_sessao8_david.py`. O repositório também mantém o ficheiro original `test_rbac.py` na raiz.

Estes resultados correspondem à execução registada e podem mudar após futuras alterações do código ou do ambiente.

## Diagramas UML — Sessões 7 e 8

Os diagramas estão em [`docs/uml/`](docs/uml/), com fontes editáveis Draw.io e exportações para consulta:

| Sessão | Diagrama | Ficheiro |
| --- | --- | --- |
| 7 — Daniel | Sequência de autenticação | [PNG](docs/uml/diagrama_sequencia_auth.png) · [Draw.io](docs/uml/diagrama_sequencia_auth.drawio) |
| 7 — David | Sequência de marcação de consulta | [PNG](docs/uml/diagrama_sequencia_consulta.png) · [Draw.io](docs/uml/diagrama_sequencia_consulta.drawio) |
| 7 — Alexandre | Casos de uso | [PNG](docs/uml/diagrama_caso_uso.png) · [Draw.io](docs/uml/diagrama_caso_uso.drawio) |
| 8 — Alexandre | Atividade de autenticação | [PNG](docs/uml/diagrama_actividade_auth.png) · [Draw.io](docs/uml/diagrama_actividade_auth.drawio) |

A Sessão 8 do Daniel incide na segurança bcrypt/JWT e a do David no controlo de acessos RBAC e respetivos testes.

## Equipa

Projeto desenvolvido em grupo:

- Daniel Silva
- Alexandre Petarli
- David Branco
- Regina Silva

## Contexto académico e estado do projeto

Projeto desenvolvido no âmbito do **Curso de Python do IEFP**, incluindo atividades da **UFCD 10789 — Programação Web com Flask**.

As tarefas previstas até às **Sessões 7 e 8** foram implementadas e integradas, com testes automatizados aprovados na validação final comunicada em dezembro de 2026. A documentação descreve o estado do projeto nessa data; eventuais melhorias futuras deverão ser verificadas e documentadas separadamente.

## Notas

- A aplicação Flask utiliza o servidor de desenvolvimento, não destinado à disponibilização em produção.
- Os ficheiros de bases de dados e segredos locais não devem ser incluídos no repositório.
- Algumas informações da ficha animal podem não estar disponíveis quando ainda não existem nos respetivos modelos ou registos.
- As proteções RBAC dos controladores Python aplicam-se às chamadas realizadas através da camada de controladores protegidos; chamadas diretas a controladores internos não substituem esta validação.
