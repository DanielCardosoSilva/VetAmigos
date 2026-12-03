
"""Modelos SQLAlchemy da aplicação web VetAmigos."""

from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db


class Utilizador(UserMixin, db.Model):
    """Conta de funcionário da aplicação web."""

    __tablename__ = "utilizadores"

    TIPOS_VALIDOS = (
        "Proprietario",
        "MedicoVeterinario",
        "Rececionista",
    )

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)

    tipo = db.Column(db.String(30), nullable=True)

    ativo = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.text("0"),
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def tem_perfil_valido(self):
        return self.tipo in self.TIPOS_VALIDOS

    @property
    def is_active(self):
        return bool(self.ativo and self.tem_perfil_valido)

    def __repr__(self):
        return (
            f"<Utilizador #{self.id}, "
            f"tipo={self.tipo}, ativo={self.ativo}>"
        )


class Cliente(db.Model):
    """Cliente da clínica veterinária."""

    __tablename__ = "cliente"

    id = db.Column(db.Integer, primary_key=True)
    nif = db.Column(db.String(20), unique=True, nullable=False)
    nome = db.Column(db.String(100), nullable=False)
    telefone = db.Column(db.String(20), nullable=True)
    email = db.Column(db.String(150), nullable=True)

    animais = db.relationship(
        "Animal",
        backref="dono",
        lazy=True,
    )

    def __repr__(self):
        return f"<Cliente {self.nome} ({self.nif})>"


class Animal(db.Model):
    """Animal registado na clínica."""

    __tablename__ = "animal"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    especie = db.Column(db.String(50), nullable=False)
    raca = db.Column(db.String(80), nullable=True)
    data_nascimento = db.Column(db.Date, nullable=True)
    peso = db.Column(db.Float, nullable=True)

    foto = db.Column(
        db.String(255),
        nullable=False,
        default="default_animal.png",
        server_default="default_animal.png",
    )

    cliente_id = db.Column(
        db.Integer,
        db.ForeignKey("cliente.id"),
        nullable=True,
    )

    ativo = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    consultas = db.relationship(
        "Consulta",
        backref="animal",
        lazy=True,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "especie": self.especie,
            "raca": self.raca,
            "data_nascimento": (
                self.data_nascimento.isoformat()
                if self.data_nascimento else None
            ),
            "peso": self.peso,
            "foto": self.foto,
            "cliente_id": self.cliente_id,
            "ativo": self.ativo,
        }

    def __repr__(self):
        return f"<Animal {self.nome} ({self.especie})>"


class Consulta(db.Model):
    """Consulta veterinária com informação clínica."""

    __tablename__ = "consulta"

    id = db.Column(db.Integer, primary_key=True)

    animal_id = db.Column(
        db.Integer,
        db.ForeignKey("animal.id"),
        nullable=False,
    )

    horario = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    motivo = db.Column(db.Text, nullable=True)

    estado = db.Column(
        db.String(30),
        default="Agendada",
        nullable=False,
    )

    diagnostico = db.Column(db.Text, nullable=True)
    tratamento = db.Column(db.Text, nullable=True)
    custo = db.Column(db.Float, nullable=True)

    # Compatibilidade com a migração clínica existente.
    veterinario_id = db.Column(
        db.Integer,
        nullable=True,
    )

    sumario = db.Column(db.Text, nullable=True)
    peso_registado = db.Column(db.Float, nullable=True)
    data_conclusao = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return (
            f"<Consulta #{self.id} - "
            f"Animal {self.animal_id} - {self.estado}>"
        )
