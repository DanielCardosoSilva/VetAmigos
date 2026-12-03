
"""Aplicação Flask do sistema veterinário VetAmigos."""

import os
import secrets

from hmac import compare_digest
from urllib.parse import urlsplit

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_wtf.csrf import validate_csrf
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from wtforms.validators import ValidationError

from extensions import db
from models import Animal, Cliente, Consulta, Utilizador
from forms import ConsultaForm
from web_permissoes import pode_aceder, exigir_modulo

from api_animais import animais_api
from animal_pages import animais_paginas
from clientes_pages import clientes_paginas
from consultas_pages import consultas_paginas
from vacinas_pages import vacinas_paginas
from medicamentos_pages import medicamentos_paginas
from receitas_pages import receitas_paginas
from faturas_pages import faturas_paginas
from relatorios_pages import relatorios_paginas


load_dotenv()

app = Flask(__name__)


def obter_chave_secreta():
    """Obtém ou cria uma chave secreta local persistente."""

    configurada = os.environ.get(
        "VETAMIGOS_FLASK_SECRET", ""
    ).strip()

    if configurada:

        if len(configurada.encode("utf-8")) < 32:
            raise RuntimeError(
                "VETAMIGOS_FLASK_SECRET deve ter pelo menos 32 bytes."
            )

        return configurada

    os.makedirs(app.instance_path, exist_ok=True)

    caminho = os.path.join(
        app.instance_path,
        ".flask_secret_key",
    )

    try:
        descritor = os.open(
            caminho,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )

    except FileExistsError:
        pass

    else:
        with os.fdopen(
            descritor,
            "w",
            encoding="utf-8",
        ) as destino:
            destino.write(
                secrets.token_urlsafe(48) + "\n"
            )

    with open(
        caminho,
        "r",
        encoding="utf-8",
    ) as origem:
        chave_local = origem.read().strip()

    if len(chave_local.encode("utf-8")) < 32:
        raise RuntimeError(
            "A chave secreta local é inválida."
        )

    return chave_local


app.config.update(
    SECRET_KEY=obter_chave_secreta(),
    SQLALCHEMY_DATABASE_URI=os.environ.get(
        "VETAMIGOS_WEB_DATABASE",
        "sqlite:///vetamigos_web.db",
    ),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)

login_manager.login_view = "auth_login"
login_manager.login_message = (
    "Inicie sessão para continuar."
)
login_manager.login_message_category = "warning"


@login_manager.user_loader
def load_user(user_id):
    """Carrega apenas funcionários ativos e com perfil válido."""

    try:
        utilizador = db.session.get(
            Utilizador,
            int(user_id),
        )

    except (ValueError, TypeError):
        return None

    if (
        utilizador is not None
        and utilizador.is_active
    ):
        return utilizador

    return None


def gerar_csrf():
    """Cria um token CSRF para formulários HTML tradicionais."""

    if "_csrf_token" not in session:
        session["_csrf_token"] = (
            secrets.token_urlsafe(32)
        )

    return session["_csrf_token"]


@app.context_processor
def adicionar_variaveis_templates():
    """Disponibiliza variáveis comuns aos templates."""

    permitir_registo = (
        db.session.query(Utilizador.id).first()
        is None
    )

    return {
        "csrf_token": gerar_csrf,
        "permitir_registo_inicial": permitir_registo,
    }


@app.before_request
def verificar_acesso_e_csrf():
    """Aplica segurança às rotas e aos pedidos que modificam dados."""

    endpoint = request.endpoint or ""
    modulo = None

    if (
        endpoint.startswith("animais_api.")
        or endpoint.startswith("animais_paginas.")
    ):
        modulo = "animal"

    elif (
        endpoint == "consultas_novo"
        or endpoint.startswith("consultas_paginas.")
    ):
        modulo = "consulta"

    elif endpoint.startswith("clientes_paginas."):
        modulo = "cliente"

    elif endpoint.startswith("relatorios_paginas."):
        modulo = "relatorio"

    elif endpoint.startswith("faturas_paginas."):
        modulo = "fatura"

    elif endpoint.startswith("receitas_paginas."):
        modulo = "receita"

    elif endpoint.startswith("medicamentos_paginas."):
        modulo = "medicamento"

    elif endpoint.startswith("vacinas_paginas."):
        modulo = "vacina"

    if modulo is not None:

        if not current_user.is_authenticated:

            if endpoint.startswith("animais_api."):
                return jsonify({
                    "erro": "Autenticação necessária."
                }), 401

            return login_manager.unauthorized()

        if not pode_aceder(current_user, modulo):

            if endpoint.startswith("animais_api."):
                return jsonify({
                    "erro": "Acesso não autorizado."
                }), 403

            abort(403)

    if request.method not in (
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
    ):
        return None

    # O agendamento de consultas usa o CSRF do Flask-WTF.
    if endpoint == "consultas_novo":

        try:
            validate_csrf(
                request.form.get("csrf_token")
            )

        except ValidationError:
            abort(
                400,
                description=(
                    "Token CSRF inválido ou ausente."
                ),
            )

        return None

    esperado = session.get("_csrf_token", "")

    recebido = (
        request.headers.get(
            "X-CSRF-Token", ""
        )
        or request.form.get(
            "_csrf_token", ""
        )
    )

    if (
        not esperado
        or not recebido
        or not compare_digest(
            esperado,
            recebido,
        )
    ):

        if endpoint.startswith("animais_api."):
            return jsonify({
                "erro": (
                    "Token CSRF inválido ou ausente."
                )
            }), 400

        abort(
            400,
            description=(
                "Token CSRF inválido ou ausente."
            ),
        )

    return None


def destino_seguro(destino):
    """Impede redirecionamentos para domínios externos."""

    if not destino:
        return None

    partes = urlsplit(destino)

    if (
        partes.scheme
        or partes.netloc
        or not destino.startswith("/")
        or destino.startswith("//")
    ):
        return None

    return destino


def validar_conta(
    nome,
    email,
    password,
    confirmar,
):
    """Valida o registo de contas web."""

    if not nome or not email or not password:
        return "Preencha os campos obrigatórios."

    if (
        len(nome) > 150
        or len(email) > 254
        or "@" not in email
    ):
        return "Nome ou email inválido."

    if len(password) < 8:
        return (
            "A palavra-passe deve ter "
            "pelo menos 8 caracteres."
        )

    if password != confirmar:
        return (
            "As palavras-passe não coincidem."
        )

    return None


app.register_blueprint(animais_api)
app.register_blueprint(animais_paginas)
app.register_blueprint(clientes_paginas)
app.register_blueprint(consultas_paginas)
app.register_blueprint(vacinas_paginas)
app.register_blueprint(medicamentos_paginas)
app.register_blueprint(receitas_paginas)
app.register_blueprint(faturas_paginas)
app.register_blueprint(relatorios_paginas)


@app.route(
    "/registo",
    methods=["GET", "POST"],
)
def auth_registo():
    """Cria o primeiro Proprietário numa instalação sem contas."""

    if (
        db.session.query(Utilizador.id).first()
        is not None
    ):
        abort(
            403,
            description=(
                "O registo inicial está encerrado. "
                "Os funcionários são criados "
                "pelo Proprietário."
            ),
        )

    if request.method == "POST":

        nome = request.form.get(
            "nome", ""
        ).strip()

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        confirmar = request.form.get(
            "confirmar", ""
        )

        erro = validar_conta(
            nome,
            email,
            password,
            confirmar,
        )

        if erro:
            flash(erro, "warning")

        else:
            proprietario = Utilizador(
                nome=nome,
                email=email,
                tipo="Proprietario",
                ativo=True,
            )

            proprietario.set_password(
                password
            )

            try:
                if (
                    db.session.query(
                        Utilizador.id
                    ).first()
                    is not None
                ):
                    abort(403)

                db.session.add(proprietario)
                db.session.commit()

            except IntegrityError:
                db.session.rollback()

                flash(
                    "Já existe uma conta nesta instalação.",
                    "warning",
                )

            else:
                login_user(proprietario)
                session.pop(
                    "_csrf_token", None
                )

                flash(
                    "Conta de Proprietário "
                    "criada com sucesso.",
                    "success",
                )

                return redirect(
                    url_for("index")
                )

    return render_template(
        "auth/registo.html"
    )


@app.route(
    "/login",
    methods=["GET", "POST"],
)
def auth_login():
    """Autentica apenas funcionários autorizados."""

    if current_user.is_authenticated:
        return redirect(
            url_for("index")
        )

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        utilizador = (
            db.session.query(Utilizador)
            .filter_by(email=email)
            .first()
        )

        if (
            utilizador is not None
            and utilizador.is_active
            and utilizador.check_password(
                password
            )
        ):
            login_user(
                utilizador,
                remember=(
                    "lembrar"
                    in request.form
                ),
            )

            session.pop(
                "_csrf_token", None
            )

            flash(
                "Sessão iniciada com sucesso.",
                "success",
            )

            destino = destino_seguro(
                request.args.get("next")
            )

            return redirect(
                destino or url_for("index")
            )

        flash(
            "Credenciais inválidas ou "
            "conta não autorizada.",
            "warning",
        )

    return render_template(
        "auth/login.html"
    )


@app.route(
    "/logout",
    methods=["POST"],
)
@login_required
def auth_logout():
    """Termina a sessão autenticada."""

    logout_user()

    session.pop(
        "_csrf_token", None
    )

    flash(
        "Sessão terminada.",
        "success",
    )

    return redirect(
        url_for("auth_login")
    )


@app.route("/")
@login_required
def index():
    """Página inicial do VetAmigos."""

    total_animais = (
        db.session.query(Animal)
        .filter_by(ativo=True)
        .count()
    )

    return render_template(
        "index.html",
        total_animais=total_animais,
    )


@app.route("/perfil")
@login_required
def perfil():
    """Página de perfil do funcionário."""

    return render_template(
        "perfil.html"
    )


@app.route("/funcionarios")
@exigir_modulo("funcionario")
def funcionarios_lista():
    """Lista as contas dos funcionários."""

    funcionarios = (
        db.session.query(Utilizador)
        .order_by(Utilizador.nome)
        .all()
    )

    return render_template(
        "funcionarios/lista.html",
        funcionarios=funcionarios,
    )


@app.route(
    "/funcionarios/novo",
    methods=["GET", "POST"],
)
@exigir_modulo("funcionario")
def funcionarios_novo():
    """Cria contas dos três perfis profissionais."""

    if request.method == "POST":

        nome = request.form.get(
            "nome", ""
        ).strip()

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        confirmar = request.form.get(
            "confirmar", ""
        )

        tipo = request.form.get(
            "tipo", ""
        )

        erro = validar_conta(
            nome,
            email,
            password,
            confirmar,
        )

        if tipo not in (
            "Proprietario",
            "MedicoVeterinario",
            "Rececionista",
        ):
            erro = (
                "Selecione um perfil autorizado."
            )

        if erro:
            flash(
                erro,
                "warning",
            )

        elif (
            db.session.query(Utilizador)
            .filter_by(email=email)
            .first()
        ):
            flash(
                "Já existe um funcionário "
                "com esse email.",
                "warning",
            )

        else:
            funcionario = Utilizador(
                nome=nome,
                email=email,
                tipo=tipo,
                ativo=True,
            )

            funcionario.set_password(
                password
            )

            try:
                db.session.add(funcionario)
                db.session.commit()

            except IntegrityError:
                db.session.rollback()

                flash(
                    "Não foi possível criar "
                    "o funcionário.",
                    "warning",
                )

            else:
                flash(
                    "Funcionário criado "
                    "com sucesso.",
                    "success",
                )

                return redirect(
                    url_for(
                        "funcionarios_lista"
                    )
                )

    return render_template(
        "funcionarios/novo.html"
    )


@app.route(
    "/funcionarios/<int:funcionario_id>/estado",
    methods=["POST"],
)
@exigir_modulo("funcionario")
def funcionarios_estado(
    funcionario_id,
):
    """Ativa ou desativa uma conta não administrativa."""

    funcionario = db.get_or_404(
        Utilizador,
        funcionario_id,
    )

    if funcionario.id == current_user.id:
        abort(
            400,
            description=(
                "Não pode desativar "
                "a própria conta."
            ),
        )

    if funcionario.tipo == "Proprietario":
        abort(
            403,
            description=(
                "A conta de Proprietário "
                "não pode ser desativada "
                "nesta página."
            ),
        )

    funcionario.ativo = (
        not funcionario.ativo
    )

    db.session.commit()

    flash(
        "Estado do funcionário atualizado.",
        "success",
    )

    return redirect(
        url_for(
            "funcionarios_lista"
        )
    )


def obter_animais_agendaveis():
    """Obtém animais ativos com tutor associado."""

    animais = (
        db.session.query(Animal)
        .filter_by(ativo=True)
        .order_by(
            Animal.nome,
            Animal.id,
        )
        .all()
    )

    return [
        animal
        for animal in animais
        if animal.dono is not None
    ]


def obter_veterinarios_ativos():
    """Obtém Médicos Veterinários ativos."""

    return (
        db.session.execute(
            db.select(Utilizador)
            .where(
                Utilizador.tipo
                == "MedicoVeterinario",
                Utilizador.ativo.is_(True),
            )
            .order_by(
                Utilizador.nome,
                Utilizador.id,
            )
        )
        .scalars()
        .all()
    )


@app.route(
    "/consultas/novo",
    methods=["GET", "POST"],
)
@exigir_modulo("consulta")
def consultas_novo():
    """Agenda uma consulta e atribui o veterinário responsável."""

    animais = (
        obter_animais_agendaveis()
    )

    veterinarios = (
        obter_veterinarios_ativos()
    )

    form = ConsultaForm()

    form.animal_id.choices = [
        (
            animal.id,
            (
                f"{animal.nome} - "
                f"{animal.dono.nome}"
            ),
        )
        for animal in animais
    ]

    form.veterinario_id.choices = [
        (
            0,
            "Selecione um Médico Veterinário",
        ),
    ] + [
        (
            vet.id,
            vet.nome,
        )
        for vet in veterinarios
    ]

    tutores = {
        str(animal.id): animal.dono.nome
        for animal in animais
    }

    if request.method == "GET":

        animal_id = request.args.get(
            "animal_id",
            type=int,
        )

        if (
            animal_id is not None
            and any(
                animal.id == animal_id
                for animal in animais
            )
        ):
            form.animal_id.data = (
                animal_id
            )

        elif animais:
            form.animal_id.data = (
                animais[0].id
            )

        if form.animal_id.data is not None:
            form.tutor.data = (
                tutores.get(
                    str(form.animal_id.data),
                    "",
                )
            )

    if form.validate_on_submit():

        animal = db.session.get(
            Animal,
            form.animal_id.data,
        )

        veterinario = db.session.get(
            Utilizador,
            form.veterinario_id.data,
        )

        if (
            animal is None
            or not animal.ativo
            or animal.dono is None
        ):
            flash(
                "O animal selecionado "
                "não está disponível.",
                "warning",
            )

        elif (
            veterinario is None
            or not veterinario.ativo
            or veterinario.tipo
            != "MedicoVeterinario"
        ):
            flash(
                "Selecione um Médico "
                "Veterinário ativo.",
                "warning",
            )

        else:
            nova_consulta = Consulta(
                animal_id=animal.id,
                veterinario_id=(
                    veterinario.id
                ),
                horario=(
                    form.data_hora.data
                ),
                motivo=(
                    form.motivo.data.strip()
                ),
                estado="Agendada",
            )

            try:
                db.session.add(
                    nova_consulta
                )
                db.session.commit()

            except SQLAlchemyError:
                db.session.rollback()

                app.logger.exception(
                    "Erro ao guardar "
                    "o agendamento."
                )

                flash(
                    "Não foi possível "
                    "agendar a consulta.",
                    "danger",
                )

            else:
                flash(
                    "Consulta agendada "
                    "com sucesso.",
                    "success",
                )

                return redirect(
                    url_for(
                        "consultas_paginas.detalhe_consulta",
                        consulta_id=(
                            nova_consulta.id
                        ),
                    )
                )

    elif request.method == "POST":

        for campo in form:
            for erro in campo.errors:
                flash(
                    (
                        f"{campo.label.text}: "
                        f"{erro}"
                    ),
                    "warning",
                )

    return render_template(
        "consultas/novo.html",
        form=form,
        tutores=tutores,
        veterinarios=veterinarios,
    )


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=False)
