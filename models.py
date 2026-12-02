
"""Modelos SQLAlchemy da aplicação web VetAmigos."""

from datetime import datetime

from extensions import db


class Cliente(db.Model):
    """Representa um cliente da clínica."""

    __tablename__ = "cliente"

    id = db.Column(db.Integer, primary_key=True)
    nif = db.Column(db.String(20), unique=True, nullable=False)
    nome = db.Column(db.String(100), nullable=False)
    telefone = db.Column(db.String(20), nullable=True)
    email = db.Column(db.String(150), nullable=True)

    animais = db.relationship(
        "Animal", backref="dono", lazy=True
    )

    def __repr__(self):
        """Apresenta uma representação simples do cliente."""
        return f"<Cliente {self.nome} ({self.nif})>"


class Animal(db.Model):
    """Representa um animal registado na clínica."""

    __tablename__ = "animal"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    especie = db.Column(db.String(50), nullable=False)
    raca = db.Column(db.String(80), nullable=True)
    data_nascimento = db.Column(db.Date, nullable=True)
    peso = db.Column(db.Float, nullable=True)

    cliente_id = db.Column(
        db.Integer,
        db.ForeignKey("cliente.id"),
        nullable=True
    )

    ativo = db.Column(
        db.Boolean, nullable=False, default=True
    )

    consultas = db.relationship(
        "Consulta", backref="animal", lazy=True
    )

    def to_dict(self):
        """Converte os campos do animal para um dicionário JSON."""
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
            "cliente_id": self.cliente_id,
            "ativo": self.ativo
        }

    def __repr__(self):
        """Apresenta uma representação simples do animal."""
        return f"<Animal {self.nome} ({self.especie})>"


class Consulta(db.Model):
    """Representa uma consulta veterinária."""

    __tablename__ = "consulta"

    id = db.Column(db.Integer, primary_key=True)

    animal_id = db.Column(
        db.Integer,
        db.ForeignKey("animal.id"),
        nullable=False
    )

    horario = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    estado = db.Column(
        db.String(30),
        default="Agendada",
        nullable=False
    )

    diagnostico = db.Column(db.Text, nullable=True)
    tratamento = db.Column(db.Text, nullable=True)
    custo = db.Column(db.Float, nullable=True)

    def __repr__(self):
        """Apresenta uma representação simples da consulta."""
        return f"<Consulta #{self.id} - Animal {self.animal_id}>"
