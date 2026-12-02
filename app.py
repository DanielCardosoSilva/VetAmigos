
"""Aplicação Flask e API REST do VetAmigos."""

import os

from dotenv import load_dotenv
from flask import Flask, render_template

from extensions import db
from models import Animal, Cliente, Consulta
from api_animais import animais_api


load_dotenv()

app = Flask(__name__)

# Obter a chave privada a partir do ambiente.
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
    SQLALCHEMY_TRACK_MODIFICATIONS=False
)

# Inicializar SQLAlchemy e registar a API de animais.
db.init_app(app)
app.register_blueprint(animais_api)


@app.route("/")
def index():
    """Apresenta o resumo dos animais ativos da clínica."""
    total_animais = (
        db.session.query(Animal)
        .filter_by(ativo=True)
        .count()
    )

    return render_template(
        "index.html",
        total_animais=total_animais
    )


# Criar as tabelas web sem modificar as tabelas da aplicação CLI.
with app.app_context():
    db.create_all()


if __name__ == "__main__":
    # Executar o servidor local sem modo de depuração.
    app.run(debug=False)
