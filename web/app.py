
"""Aplicação Flask do VetAmigos com autenticação Flask-Login."""

import os
import secrets
from hmac import compare_digest
from urllib.parse import urlsplit

from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session, abort
)
from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user
)
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Utilizador


app = Flask(__name__)

# Exigir uma chave privada para assinar as sessões do Flask.
chave = os.environ.get("VETAMIGOS_FLASK_SECRET", "")

if len(chave.encode("utf-8")) < 32:
    raise RuntimeError(
        "Defina VETAMIGOS_FLASK_SECRET com pelo menos 32 bytes."
    )

app.config.update(
    SECRET_KEY=chave,
    SQLALCHEMY_DATABASE_URI="sqlite:///vetamigos_web.db",
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax"
)

db.init_app(app)

# Configurar a gestão de sessões de utilizadores.
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "auth_login"
login_manager.login_message = "Inicie sessão para continuar."
login_manager.login_message_category = "warning"


@login_manager.user_loader
def load_user(user_id):
    """Recupera o utilizador identificado na sessão Flask."""
    try:
        return db.session.get(Utilizador, int(user_id))
    except (ValueError, TypeError):
        return None


def gerar_csrf():
    """Cria ou recupera um token CSRF associado à sessão."""
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)

    return session["_csrf_token"]


@app.context_processor
def adicionar_csrf():
    """Disponibiliza o token CSRF aos templates HTML."""
    return {"csrf_token": gerar_csrf}


@app.before_request
def verificar_csrf():
    """Valida o token CSRF em pedidos que alteram dados."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        esperado = session.get("_csrf_token", "")
        recebido = request.form.get("_csrf_token", "")

        if (
            not esperado
            or not recebido
            or not compare_digest(esperado, recebido)
        ):
            abort(400, description="Pedido inválido: token CSRF.")


def destino_seguro(destino):
    """Aceita apenas destinos internos da aplicação."""
    if not destino:
        return None

    partes = urlsplit(destino)

    if partes.scheme or partes.netloc or not destino.startswith("/"):
        return None

    if destino.startswith("//"):
        return None

    return destino


@app.route("/registo", methods=["GET", "POST"])
def auth_registo():
    """Apresenta o registo e cria contas de utilizador."""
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
            flash("A palavra-passe deve ter pelo menos 8 caracteres.", "warning")
        elif password != confirmar:
            flash("As palavras-passe não coincidem.", "warning")
        elif db.session.query(Utilizador).filter_by(email=email).first():
            flash("Este email já está registado.", "warning")
        else:
            utilizador = Utilizador(nome=nome, email=email)
            utilizador.set_password(password)

            try:
                db.session.add(utilizador)
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Não foi possível registar este email.", "warning")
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
    """Termina a sessão autenticada."""
    logout_user()
    session.clear()
    flash("Sessão terminada.", "success")
    return redirect(url_for("auth_login"))


@app.route("/")
@login_required
def index():
    """Apresenta a página principal apenas a utilizadores autenticados."""
    return render_template("index.html")


@app.route("/perfil")
@login_required
def perfil():
    """Apresenta o perfil do utilizador autenticado."""
    return render_template("perfil.html")


# Criar as tabelas necessárias sem alterar a BD da aplicação Tkinter.
with app.app_context():
    db.create_all()


if __name__ == "__main__":
    # Executar apenas em ambiente local de desenvolvimento.
    app.run(debug=False)
