
"""Páginas web para gestão de animais do VetAmigos."""

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import joinedload, selectinload

from api_animais import validar_dados
from extensions import db
from models import Animal, Cliente
from web_permissoes import exigir_modulo


animais_paginas = Blueprint("animais_paginas", __name__)


def clientes_disponiveis():
    """Devolve os clientes disponíveis para associação."""
    return db.session.execute(
        db.select(Cliente).order_by(Cliente.nome, Cliente.id)
    ).scalars().all()


def dados_formulario():
    """Converte os campos HTML para o formato da API."""

    nascimento = request.form.get(
        "data_nascimento", ""
    ).strip()

    peso = request.form.get("peso", "").strip()
    cliente_id = request.form.get("cliente_id", "").strip()

    dados = {
        "nome": request.form.get("nome", "").strip(),
        "especie": request.form.get("especie", "").strip(),
        "raca": request.form.get("raca", "").strip() or None,
        "data_nascimento": nascimento or None,
        "peso": peso or None,
    }

    if not cliente_id.isascii() or not cliente_id.isdigit():
        return None, "Selecione um proprietário válido."

    dados["cliente_id"] = int(cliente_id)

    return dados, None


def validar_formulario(criacao=False):
    """Reutiliza a validação da API REST de animais."""

    dados, erro = dados_formulario()

    if erro:
        return None, erro

    atributos, erro_api = validar_dados(
        dados,
        criacao=criacao,
    )

    if erro_api:
        return None, erro_api[0]

    if atributos.get("cliente_id") is None:
        return None, "O animal deve ter um proprietário."

    return atributos, None


@animais_paginas.get("/animais")
@exigir_modulo("animal")
def listar_animais_pagina():
    """Lista animais ativos e arquivados."""

    animais = db.session.execute(
        db.select(Animal)
        .order_by(Animal.nome, Animal.id)
    ).scalars().all()

    return render_template(
        "animais/lista.html",
        animais=animais,
    )


@animais_paginas.get("/animais/<int:animal_id>")
@exigir_modulo("animal")
def detalhe_animal(animal_id):
    """Apresenta a ficha e o histórico clínico."""

    animal = db.session.execute(
        db.select(Animal)
        .options(
            joinedload(Animal.dono),
            selectinload(Animal.consultas),
        )
        .where(Animal.id == animal_id)
    ).scalar_one_or_none()

    if animal is None:
        abort(404)

    consultas = sorted(
        animal.consultas,
        key=lambda consulta: consulta.horario,
        reverse=True,
    )

    return render_template(
        "animais/detalhe.html",
        animal=animal,
        consultas=consultas,
    )


@animais_paginas.route(
    "/animais/novo",
    methods=["GET", "POST"],
)
@exigir_modulo("animal")
def novo_animal():
    """Regista um animal associado a um cliente."""

    clientes = clientes_disponiveis()

    if request.method == "POST":

        atributos, erro = validar_formulario(criacao=True)

        if erro:
            flash(erro, "warning")

        else:
            animal = Animal(
                **atributos,
                ativo=True,
            )

            try:
                db.session.add(animal)
                db.session.commit()

            except SQLAlchemyError:
                db.session.rollback()

                flash(
                    "Não foi possível registar o animal.",
                    "danger",
                )

            else:
                flash(
                    "Animal registado com sucesso!",
                    "success",
                )

                return redirect(
                    url_for(
                        "animais_paginas.detalhe_animal",
                        animal_id=animal.id,
                    )
                )

    return render_template(
        "animais/formulario.html",
        animal=None,
        clientes=clientes,
        titulo="Novo animal",
    )


@animais_paginas.route(
    "/animais/<int:animal_id>/editar",
    methods=["GET", "POST"],
)
@exigir_modulo("animal")
def editar_animal(animal_id):
    """Atualiza os dados de um animal ativo."""

    animal = db.get_or_404(Animal, animal_id)

    if not animal.ativo:
        abort(
            403,
            description="Não é possível editar um animal arquivado.",
        )

    clientes = clientes_disponiveis()

    if request.method == "POST":

        atributos, erro = validar_formulario()

        if erro:
            flash(erro, "warning")

        else:
            for campo, valor in atributos.items():
                setattr(animal, campo, valor)

            try:
                db.session.commit()

            except SQLAlchemyError:
                db.session.rollback()

                flash(
                    "Não foi possível atualizar o animal.",
                    "danger",
                )

            else:
                flash(
                    "Animal atualizado com sucesso!",
                    "success",
                )

                return redirect(
                    url_for(
                        "animais_paginas.detalhe_animal",
                        animal_id=animal.id,
                    )
                )

    return render_template(
        "animais/formulario.html",
        animal=animal,
        clientes=clientes,
        titulo="Editar animal",
    )


@animais_paginas.post("/animais/<int:animal_id>/arquivar")
@exigir_modulo("animal")
def arquivar_animal(animal_id):
    """Arquiva um animal sem eliminar o histórico clínico."""

    animal = db.get_or_404(Animal, animal_id)

    if not animal.ativo:
        flash(
            "Este animal já está arquivado.",
            "warning",
        )
        return redirect(
            url_for("animais_paginas.listar_animais_pagina")
        )

    animal.ativo = False

    try:
        db.session.commit()

    except SQLAlchemyError:
        db.session.rollback()

        flash(
            "Não foi possível arquivar o animal.",
            "danger",
        )

    else:
        flash(
            "Animal arquivado com sucesso. "
            "O histórico clínico foi preservado.",
            "success",
        )

    return redirect(
        url_for("animais_paginas.listar_animais_pagina")
    )


@animais_paginas.post("/animais/<int:animal_id>/reativar")
@exigir_modulo("animal")
def reativar_animal(animal_id):
    """Reativa um animal arquivado, preservando os seus dados."""

    animal = db.get_or_404(Animal, animal_id)

    if animal.ativo:
        flash(
            "Este animal já está ativo.",
            "warning",
        )
        return redirect(
            url_for("animais_paginas.listar_animais_pagina")
        )

    animal.ativo = True

    try:
        db.session.commit()

    except SQLAlchemyError:
        db.session.rollback()

        flash(
            "Não foi possível reativar o animal.",
            "danger",
        )

    else:
        flash(
            "Animal reativado com sucesso!",
            "success",
        )

    return redirect(
        url_for("animais_paginas.listar_animais_pagina")
    )
