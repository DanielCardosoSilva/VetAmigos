
"""Gestão web dos registos de vacinação do VetAmigos."""

from datetime import date

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import joinedload

from extensions import db
from models import Animal, Utilizador
from web_permissoes import exigir_modulo


vacinas_paginas = Blueprint("vacinas_paginas", __name__)


class RegistoVacina(db.Model):
    """Registo de uma vacina administrada a um animal."""

    __tablename__ = "registo_vacina_web"

    id = db.Column(db.Integer, primary_key=True)

    animal_id = db.Column(
        db.Integer,
        db.ForeignKey("animal.id"),
        nullable=False,
    )

    veterinario_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id"),
        nullable=False,
    )

    nome_vacina = db.Column(
        db.String(150),
        nullable=False,
    )

    data_administracao = db.Column(
        db.Date,
        nullable=False,
    )

    proxima_dose = db.Column(
        db.Date,
        nullable=True,
    )

    lote = db.Column(
        db.String(100),
        nullable=True,
    )

    observacoes = db.Column(
        db.Text,
        nullable=True,
    )

    animal = db.relationship(
        "Animal",
        backref="registos_vacinacao_web",
    )

    veterinario = db.relationship("Utilizador")


def animais_disponiveis():
    """Devolve animais ativos que podem receber vacinas."""
    return db.session.execute(
        db.select(Animal)
        .where(Animal.ativo.is_(True))
        .order_by(Animal.nome, Animal.id)
    ).scalars().all()


def veterinarios_disponiveis():
    """Devolve Médicos Veterinários ativos."""
    return db.session.execute(
        db.select(Utilizador)
        .where(
            Utilizador.tipo == "MedicoVeterinario",
            Utilizador.ativo.is_(True),
        )
        .order_by(Utilizador.nome, Utilizador.id)
    ).scalars().all()


def validar_formulario():
    """Valida os campos de um registo de vacinação."""

    animal_texto = request.form.get(
        "animal_id", ""
    ).strip()

    veterinario_texto = request.form.get(
        "veterinario_id", ""
    ).strip()

    nome_vacina = request.form.get(
        "nome_vacina", ""
    ).strip()

    administracao_texto = request.form.get(
        "data_administracao", ""
    ).strip()

    proxima_texto = request.form.get(
        "proxima_dose", ""
    ).strip()

    lote = request.form.get(
        "lote", ""
    ).strip()

    observacoes = request.form.get(
        "observacoes", ""
    ).strip()

    if not animal_texto.isascii() or not animal_texto.isdigit():
        return None, "Selecione um animal válido."

    if not veterinario_texto.isascii() or not veterinario_texto.isdigit():
        return None, "Selecione um Médico Veterinário válido."

    animal = db.session.get(
        Animal,
        int(animal_texto),
    )

    veterinario = db.session.get(
        Utilizador,
        int(veterinario_texto),
    )

    if animal is None or not animal.ativo:
        return None, "O animal selecionado não está ativo."

    if (
        veterinario is None
        or not veterinario.ativo
        or veterinario.tipo != "MedicoVeterinario"
    ):
        return None, "O Médico Veterinário não está ativo."

    if not nome_vacina or len(nome_vacina) > 150:
        return None, "Indique uma vacina válida."

    if len(lote) > 100:
        return None, "O número do lote é demasiado longo."

    if len(observacoes) > 5000:
        return None, "As observações são demasiado longas."

    try:
        administracao = date.fromisoformat(
            administracao_texto
        )
    except ValueError:
        return None, "Indique a data de administração."

    if administracao > date.today():
        return None, (
            "Não pode registar uma vacina como administrada "
            "numa data futura."
        )

    proxima_dose = None

    if proxima_texto:
        try:
            proxima_dose = date.fromisoformat(
                proxima_texto
            )
        except ValueError:
            return None, "A data da próxima dose é inválida."

        if proxima_dose <= administracao:
            return None, (
                "A próxima dose deve ser posterior "
                "à administração."
            )

    # O Proprietário gere o módulo, mas o registo clínico
    # deve identificar o Médico Veterinário responsável.
    if current_user.tipo == "MedicoVeterinario":
        if veterinario.id != current_user.id:
            return None, (
                "Só pode registar vacinas administradas "
                "por si."
            )

    return {
        "animal_id": animal.id,
        "veterinario_id": veterinario.id,
        "nome_vacina": nome_vacina,
        "data_administracao": administracao,
        "proxima_dose": proxima_dose,
        "lote": lote or None,
        "observacoes": observacoes or None,
    }, None


@vacinas_paginas.get("/vacinas")
@exigir_modulo("vacina")
def listar_vacinas():
    """Lista os registos de vacinação da clínica."""

    registos = db.session.execute(
        db.select(RegistoVacina)
        .options(
            joinedload(RegistoVacina.animal),
            joinedload(RegistoVacina.veterinario),
        )
        .order_by(
            RegistoVacina.data_administracao.desc(),
            RegistoVacina.id.desc(),
        )
    ).scalars().all()

    return render_template(
        "vacinas/lista.html",
        registos=registos,
        hoje=date.today(),
    )


@vacinas_paginas.route(
    "/vacinas/novo",
    methods=["GET", "POST"],
)
@exigir_modulo("vacina")
def nova_vacina():
    """Regista uma vacina administrada."""

    animais = animais_disponiveis()
    veterinarios = veterinarios_disponiveis()

    if request.method == "POST":
        dados, erro = validar_formulario()

        if erro:
            flash(erro, "warning")

        else:
            registo = RegistoVacina(**dados)

            try:
                db.session.add(registo)
                db.session.commit()

            except SQLAlchemyError:
                db.session.rollback()

                flash(
                    "Não foi possível guardar a vacinação.",
                    "danger",
                )

            else:
                flash(
                    "Vacinação registada com sucesso!",
                    "success",
                )

                return redirect(
                    url_for(
                        "vacinas_paginas.listar_vacinas"
                    )
                )

    return render_template(
        "vacinas/novo.html",
        animais=animais,
        veterinarios=veterinarios,
        hoje=date.today().isoformat(),
    )
