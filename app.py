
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
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Animal, Cliente, Consulta, Utilizador
from api_animais import animais_api


load_dotenv()

app = Flask(__name__)

# Configuração da aplicação.
chave = os.environ.get("VETAMIGOS_FLASK_SECRET", "")

if len(chave.encode("utf-8")) < 32:
    raise RuntimeError(
        "Defina VETAMIGOS_FLASK_SECRET com pelo menos 32 bytes."
    )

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

    # Os endpoints da API exigem autenticação.
    if request.endpoint and request.endpoint.startswith(
        "animais_api."
    ):
        if not current_user.is_authenticated:
            return jsonify({
                "erro": "Autenticação necessária."
            }), 401

    # Pedidos de leitura não modificam dados.
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return None

    esperado = session.get("_csrf_token", "")

    # Pedidos JSON usam o cabeçalho X-CSRF-Token.
    # Formulários HTML enviam o campo _csrf_token.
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

        abort(400, description="Token CSRF inválido ou ausente.")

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


# Criar tabelas em falta na base de dados web.
with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=False)
