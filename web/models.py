
"""Modelos da aplicação web VetAmigos."""

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db


class Utilizador(UserMixin, db.Model):
    """Representa um utilizador autenticável da aplicação Flask."""

    __tablename__ = "utilizadores"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)

    def set_password(self, password):
        """Guarda exclusivamente o hash seguro da palavra-passe."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verifica a palavra-passe sem consultar o valor original."""
        return check_password_hash(self.password_hash, password)
