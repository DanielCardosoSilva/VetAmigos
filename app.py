
"""Aplicação Flask do VetAmigos com API REST e Flask-Login."""

import os
import secrets
from hmac import compare_digest
from urllib.parse import urlsplit

from dotenv import load_dotenv
from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session, abort, jsonify
)
from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user
)
from flask_wtf.csrf import validate_csrf
from wtforms.validators import ValidationError
from forms import ConsultaForm
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Animal, Cliente, Consulta, Utilizador
from api_animais import animais_api


load_dotenv()

app = Flask(__name__)

# Configuração da aplicação.
def obter_chave_secreta():
    """Devolve uma chave persistente para a instalacao local."""

    # Uma chave definida explicitamente tem prioridade.
    configurada = os.environ.get(
        "VETAMIGOS_FLASK_SECRET", ""
    ).strip()

    if configurada:
        if len(configurada.encode("utf-8")) < 32:
            raise RuntimeError(
                "VETAMIGOS_FLASK_SECRET deve ter pelo menos 32 bytes."
            )

        return configurada

    # Sem configuracao explicita, usar uma chave local persistente.
    os.makedirs(app.instance_path, exist_ok=True)

    caminho = os.path.join(
        app.instance_path,
        ".flask_secret_key"
    )

    # Criar o ficheiro apenas se ainda nao existir.
    # O modo de criacao exclusiva evita substituir uma chave existente.
    try:
        descritor = os.open(
            caminho,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600
        )
    except FileExistsError:
        pass
    else:
        with os.fdopen(descritor, "w", encoding="utf-8") as destino:
            destino.write(secrets.token_urlsafe(48) + "\n")

    # Nas execucoes seguintes, recuperar a mesma chave.
    with open(caminho, "r", encoding="utf-8") as origem:
        chave_local = origem.read().strip()

    if len(chave_local.encode("utf-8")) < 32:
        raise RuntimeError(
            "A chave secreta local e invalida. "
            "Verifique o ficheiro em instance/."
        )

    return chave_local


chave = obter_chave_secreta()


app.config.update(
    SECRET_KEY=chave,
    SQLALCHEMY_DATABASE_URI=os.environ.get(
        "VETAMIGOS_WEB_DATABASE",
        "sqlite:///vetamigos_web.db"
    ),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax"
)

db.init_app(app)

# Configuração do Flask-Login.
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "auth_login"
login_manager.login_message = "Inicie sessão para continuar."
login_manager.login_message_category = "warning"


@login_manager.user_loader
def load_user(user_id):
    """Recupera o utilizador identificado na sessão."""
    try:
        return db.session.get(Utilizador, int(user_id))
    except (ValueError, TypeError):
        return None


def gerar_csrf():
    """Cria ou recupera um token CSRF da sessão."""
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)

    return session["_csrf_token"]


@app.context_processor
def adicionar_csrf():
    """Disponibiliza csrf_token() aos templates."""
    return {"csrf_token": gerar_csrf}



@app.before_request
def verificar_acesso_e_csrf():
    """Protege a API e valida pedidos que modificam dados."""

    # A API exige autenticação.
    if request.endpoint and request.endpoint.startswith(
        "animais_api."
    ):
        if not current_user.is_authenticated:
            return jsonify({
                "erro": "Autenticação necessária."
            }), 401

    # Pedidos GET não precisam de token CSRF.
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return None

    # Consultas: validar o token próprio do Flask-WTF.
    if request.endpoint == "consultas_novo":
        try:
            validate_csrf(request.form.get("csrf_token"))
        except ValidationError:
            abort(
                400,
                description="Token CSRF inválido ou ausente."
            )

        return None

    # Restantes rotas: manter a proteção CSRF existente.
    esperado = session.get("_csrf_token", "")

    recebido = (
        request.headers.get("X-CSRF-Token", "")
        or request.form.get("_csrf_token", "")
    )

    if (
        not esperado
        or not recebido
        or not compare_digest(esperado, recebido)
    ):
        if request.endpoint and request.endpoint.startswith(
            "animais_api."
        ):
            return jsonify({
                "erro": "Token CSRF inválido ou ausente."
            }), 400

        abort(
            400,
            description="Token CSRF inválido ou ausente."
        )

    return None



def destino_seguro(destino):
    """Permite apenas redirecionamentos internos."""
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


# API REST do Alexandre.
app.register_blueprint(animais_api)

from animal_pages import animais_paginas
app.register_blueprint(animais_paginas)


# Rotas de autenticação.
@app.route("/registo", methods=["GET", "POST"])
def auth_registo():
    """Regista um utilizador com palavra-passe protegida."""
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirmar = request.form.get("confirmar", "")

        if not nome or not email or not password:
            flash("Preencha todos os campos obrigatórios.", "warning")

        elif len(nome) > 150 or len(email) > 254 or "@" not in email:
            flash("Nome ou email inválido.", "warning")

        elif len(password) < 8:
            flash(
                "A palavra-passe deve ter pelo menos 8 caracteres.",
                "warning"
            )

        elif password != confirmar:
            flash("As palavras-passe não coincidem.", "warning")

        elif db.session.query(Utilizador).filter_by(
            email=email
        ).first():
            flash("Este email já está registado.", "warning")

        else:
            utilizador = Utilizador(
                nome=nome,
                email=email
            )
            utilizador.set_password(password)

            try:
                db.session.add(utilizador)
                db.session.commit()

            except IntegrityError:
                db.session.rollback()
                flash(
                    "Não foi possível registar este email.",
                    "warning"
                )

            else:
                login_user(utilizador)
                session.pop("_csrf_token", None)

                flash("Conta criada com sucesso.", "success")
                return redirect(url_for("index"))

    return render_template("auth/registo.html")


@app.route("/login", methods=["GET", "POST"])
def auth_login():
    """Autentica um utilizador com email e palavra-passe."""
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        utilizador = db.session.query(Utilizador).filter_by(
            email=email
        ).first()

        if utilizador and utilizador.check_password(password):
            login_user(
                utilizador,
                remember="lembrar" in request.form
            )

            session.pop("_csrf_token", None)
            flash("Sessão iniciada com sucesso.", "success")

            destino = destino_seguro(request.args.get("next"))

            return redirect(destino or url_for("index"))

        flash("Email ou palavra-passe incorretos.", "error")

    return render_template("auth/login.html")


@app.route("/logout", methods=["POST"])
@login_required
def auth_logout():
    """Termina a sessão e a autenticação persistente."""
    logout_user()

    # Remove o token CSRF antigo sem apagar as
    # instruções internas do Flask-Login.
    session.pop("_csrf_token", None)

    flash("Sessão terminada.", "success")
    return redirect(url_for("auth_login"))


# Rotas protegidas.
@app.route("/")
@login_required
def index():
    """Apresenta a página principal da clínica."""
    total_animais = (
        db.session.query(Animal)
        .filter_by(ativo=True)
        .count()
    )

    return render_template(
        "index.html",
        total_animais=total_animais
    )


@app.route("/perfil")
@login_required
def perfil():
    """Apresenta o perfil do utilizador autenticado."""
    return render_template("perfil.html")


@app.route("/consultas/novo", methods=["GET", "POST"])
@login_required
def consultas_novo():
    """Permite agendar consultas para animais ativos."""

    # Apenas animais ativos com um tutor associado.
    animais = (
        db.session.query(Animal)
        .filter_by(ativo=True)
        .order_by(Animal.nome)
        .all()
    )

    animais = [
        animal for animal in animais
        if animal.dono is not None
    ]

    form = ConsultaForm()

    # Preencher as opções do formulário.
    form.animal_id.choices = [
        (
            animal.id,
            f"{animal.nome} - {animal.dono.nome}"
        )
        for animal in animais
    ]

    # Associar cada animal ao nome do seu tutor.
    tutores = {
        str(animal.id): animal.dono.nome
        for animal in animais
    }

    if form.validate_on_submit():

        animal = db.session.get(
            Animal,
            form.animal_id.data
        )

        # Validar novamente a associação na base de dados.
        if (
            animal is None
            or not animal.ativo
            or animal.dono is None
        ):
            flash(
                "O animal selecionado não está disponível.",
                "warning"
            )

        else:
            nova_consulta = Consulta(
                animal_id=animal.id,
                horario=form.data_hora.data,
                motivo=form.motivo.data.strip(),
                estado="Agendada"
            )

            try:
                db.session.add(nova_consulta)
                db.session.commit()

            except Exception:
                db.session.rollback()

                app.logger.exception(
                    "Erro ao guardar o agendamento."
                )

                flash(
                    "Não foi possível agendar a consulta.",
                    "error"
                )

            else:
                flash(
                    "Consulta agendada com sucesso!",
                    "success"
                )

                return redirect(url_for("index"))

    return render_template(
        "consultas/novo.html",
        form=form,
        tutores=tutores
    )


# Criar tabelas em falta na base de dados web.
with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=False)
