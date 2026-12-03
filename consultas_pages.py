
"""Gestão web das consultas veterinárias do VetAmigos."""

from datetime import datetime
from decimal import Decimal, InvalidOperation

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
from models import Animal, Consulta, Utilizador
from web_permissoes import exigir_modulo


consultas_paginas = Blueprint("consultas_paginas", __name__)

ESTADO_AGENDADA = "Agendada"
ESTADO_CANCELADA = "Cancelada"
ESTADO_CONCLUIDA = "Concluida"

ESTADOS_VALIDOS = (
    ESTADO_AGENDADA,
    ESTADO_CANCELADA,
    ESTADO_CONCLUIDA,
)


def obter_consulta(consulta_id):
    """Obtém uma consulta existente ou devolve 404."""
    return db.get_or_404(Consulta, consulta_id)


def veterinarios_ativos():
    """Devolve os funcionários veterinários ativos."""
    return (
        db.session.execute(
            db.select(Utilizador)
            .where(
                Utilizador.tipo == "MedicoVeterinario",
                Utilizador.ativo.is_(True),
            )
            .order_by(Utilizador.nome, Utilizador.id)
        )
        .scalars()
        .all()
    )


def obter_veterinario(consulta):
    """Identifica o veterinário associado a uma consulta."""
    if consulta.veterinario_id is None:
        return None

    return db.session.get(
        Utilizador,
        consulta.veterinario_id,
    )


def pode_concluir_consulta(consulta):
    """Apenas o veterinário responsável e ativo pode concluir."""
    return bool(
        current_user.is_authenticated
        and current_user.tipo == "MedicoVeterinario"
        and current_user.ativo
        and consulta.veterinario_id == current_user.id
        and consulta.estado == ESTADO_AGENDADA
    )


def validar_valor_decimal(texto, minimo, maximo, obrigatorio=False):
    """Valida um número decimal com até duas casas decimais."""

    texto = texto.strip().replace(",", ".")

    if not texto:
        if obrigatorio:
            return None, "O valor é obrigatório."
        return None, None

    try:
        valor = Decimal(texto)

    except InvalidOperation:
        return None, "Introduza um valor numérico válido."

    if not valor.is_finite() or not (minimo <= valor <= maximo):
        return None, "O valor está fora dos limites permitidos."

    if valor.as_tuple().exponent < -2:
        return None, "Utilize no máximo duas casas decimais."

    return float(valor), None


@consultas_paginas.get("/consultas")
@exigir_modulo("consulta")
def listar_consultas():
    """Lista e permite filtrar consultas."""

    estado = request.args.get("estado", "").strip()

    consulta_sql = db.select(Consulta).options(
        joinedload(Consulta.animal).joinedload(Animal.dono)
    )

    if estado in ESTADOS_VALIDOS:
        consulta_sql = consulta_sql.where(
            Consulta.estado == estado
        )

    consulta_sql = consulta_sql.order_by(
        Consulta.horario.desc(),
        Consulta.id.desc(),
    )

    consultas = (
        db.session.execute(consulta_sql)
        .scalars()
        .all()
    )

    return render_template(
        "consultas/lista.html",
        consultas=consultas,
        estado_selecionado=estado,
    )


@consultas_paginas.get("/consultas/<int:consulta_id>")
@exigir_modulo("consulta")
def detalhe_consulta(consulta_id):
    """Apresenta a ficha da consulta."""

    consulta = obter_consulta(consulta_id)

    return render_template(
        "consultas/detalhe.html",
        consulta=consulta,
        veterinario=obter_veterinario(consulta),
        pode_concluir=pode_concluir_consulta(consulta),
    )


@consultas_paginas.route(
    "/consultas/<int:consulta_id>/editar",
    methods=["GET", "POST"],
)
@exigir_modulo("consulta")
def editar_consulta(consulta_id):
    """Reagenda e atribui veterinário a uma consulta agendada."""

    consulta = obter_consulta(consulta_id)

    if consulta.estado != ESTADO_AGENDADA:
        abort(
            403,
            description="Apenas consultas agendadas podem ser editadas.",
        )

    veterinarios = veterinarios_ativos()

    if request.method == "POST":

        horario_texto = request.form.get(
            "horario", ""
        ).strip()

        motivo = request.form.get(
            "motivo", ""
        ).strip()

        veterinario_texto = request.form.get(
            "veterinario_id", ""
        ).strip()

        erro = None
        horario = None
        veterinario_id = None

        try:
            horario = datetime.strptime(
                horario_texto,
                "%Y-%m-%dT%H:%M",
            )
        except ValueError:
            erro = "Introduza uma data e hora válidas."

        if not erro and horario <= datetime.now():
            erro = "A consulta deve estar marcada para uma data futura."

        if not erro and (not motivo or len(motivo) > 5000):
            erro = "Indique um motivo com até 5000 caracteres."

        if not erro and veterinario_texto:

            if (
                not veterinario_texto.isascii()
                or not veterinario_texto.isdigit()
            ):
                erro = "Selecione um veterinário válido."

            else:
                veterinario_id = int(veterinario_texto)

                if not any(
                    vet.id == veterinario_id
                    for vet in veterinarios
                ):
                    erro = "O veterinário selecionado não está ativo."

        if erro:
            flash(erro, "warning")

        else:
            consulta.horario = horario
            consulta.motivo = motivo
            consulta.veterinario_id = veterinario_id

            try:
                db.session.commit()

            except SQLAlchemyError:
                db.session.rollback()
                flash(
                    "Não foi possível atualizar a consulta.",
                    "danger",
                )

            else:
                flash(
                    "Consulta atualizada com sucesso.",
                    "success",
                )

                return redirect(
                    url_for(
                        "consultas_paginas.detalhe_consulta",
                        consulta_id=consulta.id,
                    )
                )

    return render_template(
        "consultas/editar.html",
        consulta=consulta,
        veterinarios=veterinarios,
    )


@consultas_paginas.post(
    "/consultas/<int:consulta_id>/cancelar"
)
@exigir_modulo("consulta")
def cancelar_consulta(consulta_id):
    """Cancela uma consulta ainda agendada."""

    consulta = obter_consulta(consulta_id)

    if consulta.estado != ESTADO_AGENDADA:
        flash(
            "Apenas consultas agendadas podem ser canceladas.",
            "warning",
        )

        return redirect(
            url_for(
                "consultas_paginas.detalhe_consulta",
                consulta_id=consulta.id,
            )
        )

    consulta.estado = ESTADO_CANCELADA

    try:
        db.session.commit()

    except SQLAlchemyError:
        db.session.rollback()
        flash(
            "Não foi possível cancelar a consulta.",
            "danger",
        )

    else:
        flash(
            "Consulta cancelada com sucesso.",
            "success",
        )

    return redirect(
        url_for(
            "consultas_paginas.detalhe_consulta",
            consulta_id=consulta.id,
        )
    )


@consultas_paginas.route(
    "/consultas/<int:consulta_id>/concluir",
    methods=["GET", "POST"],
)
@exigir_modulo("consulta")
def concluir_consulta(consulta_id):
    """Regista o resultado clínico da consulta."""

    consulta = obter_consulta(consulta_id)

    if not pode_concluir_consulta(consulta):
        abort(
            403,
            description=(
                "A conclusão clínica está reservada "
                "ao Médico Veterinário responsável."
            ),
        )

    if request.method == "POST":

        diagnostico = request.form.get(
            "diagnostico", ""
        ).strip()

        tratamento = request.form.get(
            "tratamento", ""
        ).strip()

        sumario = request.form.get(
            "sumario", ""
        ).strip()

        custo_texto = request.form.get(
            "custo", ""
        )

        peso_texto = request.form.get(
            "peso_registado", ""
        )

        erro = None

        if not diagnostico or len(diagnostico) > 10000:
            erro = "O diagnóstico é obrigatório, com até 10000 caracteres."

        elif len(tratamento) > 10000:
            erro = "O tratamento é demasiado longo."

        elif len(sumario) > 10000:
            erro = "O sumário clínico é demasiado longo."

        custo, erro_custo = validar_valor_decimal(
            custo_texto,
            Decimal("0"),
            Decimal("999999.99"),
            obrigatorio=True,
        )

        peso, erro_peso = validar_valor_decimal(
            peso_texto,
            Decimal("0.01"),
            Decimal("9999.99"),
        )

        if not erro and erro_custo:
            erro = f"Custo: {erro_custo}"

        if not erro and erro_peso:
            erro = f"Peso: {erro_peso}"

        if erro:
            flash(erro, "warning")

        else:
            consulta.diagnostico = diagnostico
            consulta.tratamento = tratamento or None
            consulta.sumario = sumario or None
            consulta.custo = custo
            consulta.peso_registado = peso
            consulta.data_conclusao = datetime.now()
            consulta.estado = ESTADO_CONCLUIDA

            # Atualizar também o peso atual do animal.
            if peso is not None and consulta.animal is not None:
                consulta.animal.peso = peso

            try:
                db.session.commit()

            except SQLAlchemyError:
                db.session.rollback()
                flash(
                    "Não foi possível concluir a consulta.",
                    "danger",
                )

            else:
                flash(
                    "Consulta concluída e informação clínica guardada.",
                    "success",
                )

                return redirect(
                    url_for(
                        "consultas_paginas.detalhe_consulta",
                        consulta_id=consulta.id,
                    )
                )

    return render_template(
        "consultas/concluir.html",
        consulta=consulta,
    )
