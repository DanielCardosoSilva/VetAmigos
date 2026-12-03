
"""Gestão web de clientes do VetAmigos."""

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from extensions import db
from models import Cliente
from web_permissoes import exigir_modulo


clientes_paginas = Blueprint("clientes_paginas", __name__)


def nif_valido(nif):
    """Valida o formato e os dígitos de controlo do NIF português."""

    if len(nif) != 9 or not nif.isascii() or not nif.isdigit():
        return False

    # Validar o dígito de controlo através do módulo 11.
    soma = sum(
        int(digito) * peso
        for digito, peso in zip(nif[:8], range(9, 1, -1))
    )

    resto = soma % 11
    controlo = 11 - resto

    if controlo >= 10:
        controlo = 0

    return controlo == int(nif[-1])


def validar_dados(nome, nif, telefone, email):
    """Valida os dados antes de criar ou atualizar um cliente."""

    if not nome or len(nome) > 100:
        return "O nome deve ter entre 1 e 100 caracteres."

    if not nif_valido(nif):
        return "Introduza um NIF português válido de 9 dígitos."

    if (
        len(telefone) != 9
        or not telefone.isascii()
        or not telefone.isdigit()
    ):
        return "O telefone deve conter exatamente 9 dígitos."

    if (
        not email
        or "@" not in email
        or len(email) > 150
    ):
        return "Introduza um email válido."

    return None


def dados_formulario():
    """Lê e normaliza os dados enviados pelo formulário."""

    return {
        "nome": request.form.get("nome", "").strip(),
        "nif": request.form.get("nif", "").strip(),
        "telefone": request.form.get("telefone", "").strip(),
        "email": request.form.get("email", "").strip(),
    }


def nif_duplicado(nif, cliente_id=None):
    """Verifica se o NIF pertence a outro cliente."""

    consulta = db.select(Cliente).where(
        Cliente.nif == nif
    )

    if cliente_id is not None:
        consulta = consulta.where(
            Cliente.id != cliente_id
        )

    return (
        db.session.execute(consulta)
        .scalar_one_or_none()
        is not None
    )


@clientes_paginas.get("/clientes")
@exigir_modulo("cliente")
def listar_clientes():
    """Lista e pesquisa clientes por nome ou NIF."""

    pesquisa = request.args.get("q", "").strip()

    consulta = db.select(Cliente)

    if pesquisa:
        consulta = consulta.where(
            db.or_(
                Cliente.nome.ilike(f"%{pesquisa}%"),
                Cliente.nif.ilike(f"%{pesquisa}%"),
            )
        )

    consulta = consulta.order_by(
        Cliente.nome,
        Cliente.id,
    )

    clientes = (
        db.session.execute(consulta)
        .scalars()
        .all()
    )

    return render_template(
        "clientes/lista.html",
        clientes=clientes,
        pesquisa=pesquisa,
    )


@clientes_paginas.route(
    "/clientes/novo",
    methods=["GET", "POST"],
)
@exigir_modulo("cliente")
def novo_cliente():
    """Regista um novo cliente."""

    if request.method == "POST":

        dados = dados_formulario()
        erro = validar_dados(**dados)

        if erro:
            flash(erro, "warning")

        elif nif_duplicado(dados["nif"]):
            flash(
                "Já existe um cliente com esse NIF.",
                "warning",
            )

        else:
            cliente = Cliente(**dados)

            try:
                db.session.add(cliente)
                db.session.commit()

            except IntegrityError:
                db.session.rollback()

                flash(
                    "Não foi possível registar o cliente. "
                    "Verifique se o NIF já existe.",
                    "warning",
                )

            else:
                flash(
                    "Cliente registado com sucesso!",
                    "success",
                )

                return redirect(
                    url_for(
                        "clientes_paginas.detalhe_cliente",
                        cliente_id=cliente.id,
                    )
                )

    return render_template(
        "clientes/formulario.html",
        cliente=None,
        titulo="Novo cliente",
    )


@clientes_paginas.get("/clientes/<int:cliente_id>")
@exigir_modulo("cliente")
def detalhe_cliente(cliente_id):
    """Apresenta os dados e os animais associados ao cliente."""

    cliente = db.session.execute(
        db.select(Cliente)
        .options(selectinload(Cliente.animais))
        .where(Cliente.id == cliente_id)
    ).scalar_one_or_none()

    if cliente is None:
        abort(404)

    animais = sorted(
        cliente.animais,
        key=lambda animal: (
            animal.nome.casefold(),
            animal.id,
        ),
    )

    return render_template(
        "clientes/detalhe.html",
        cliente=cliente,
        animais=animais,
    )


@clientes_paginas.route(
    "/clientes/<int:cliente_id>/editar",
    methods=["GET", "POST"],
)
@exigir_modulo("cliente")
def editar_cliente(cliente_id):
    """Edita os dados do cliente, incluindo o NIF."""

    cliente = db.get_or_404(
        Cliente,
        cliente_id,
    )

    if request.method == "POST":

        dados = dados_formulario()
        erro = validar_dados(**dados)

        if erro:
            flash(erro, "warning")

        elif nif_duplicado(
            dados["nif"],
            cliente_id=cliente.id,
        ):
            flash(
                "O NIF introduzido já pertence a outro cliente.",
                "warning",
            )

        else:
            cliente.nome = dados["nome"]
            cliente.nif = dados["nif"]
            cliente.telefone = dados["telefone"]
            cliente.email = dados["email"]

            try:
                db.session.commit()

            except IntegrityError:
                db.session.rollback()

                flash(
                    "Não foi possível atualizar o cliente. "
                    "Verifique se o NIF já existe.",
                    "warning",
                )

            else:
                flash(
                    "Cliente atualizado com sucesso!",
                    "success",
                )

                return redirect(
                    url_for(
                        "clientes_paginas.detalhe_cliente",
                        cliente_id=cliente.id,
                    )
                )

    return render_template(
        "clientes/formulario.html",
        cliente=cliente,
        titulo="Editar cliente",
    )
