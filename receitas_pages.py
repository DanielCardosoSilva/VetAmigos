
"""Receitas médicas com desconto automático de stock no VetAmigos."""

from datetime import datetime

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
from sqlalchemy.orm import joinedload, selectinload

from extensions import db
from models import Animal, Consulta
from medicamentos_pages import MedicamentoWeb, MovimentoStockWeb
from web_permissoes import exigir_modulo


receitas_paginas = Blueprint("receitas_paginas", __name__)

MAX_MEDICAMENTOS = 20


class ReceitaWeb(db.Model):
    """Receita emitida por um Médico Veterinário."""

    __tablename__ = "receita_web"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    consulta_id = db.Column(
        db.Integer,
        db.ForeignKey("consulta.id"),
        nullable=False,
    )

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

    data_emissao = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
    )

    observacoes = db.Column(
        db.Text,
        nullable=True,
    )

    consulta = db.relationship("Consulta")
    animal = db.relationship("Animal")
    veterinario = db.relationship("Utilizador")

    itens = db.relationship(
        "ItemReceitaWeb",
        back_populates="receita",
        order_by="ItemReceitaWeb.id",
    )


class ItemReceitaWeb(db.Model):
    """Medicamento, quantidade e posologia de uma receita."""

    __tablename__ = "item_receita_web"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    receita_id = db.Column(
        db.Integer,
        db.ForeignKey("receita_web.id"),
        nullable=False,
    )

    medicamento_id = db.Column(
        db.Integer,
        db.ForeignKey("medicamento_web.id"),
        nullable=False,
    )

    quantidade = db.Column(
        db.Integer,
        nullable=False,
    )

    posologia = db.Column(
        db.String(500),
        nullable=False,
    )

    __table_args__ = (
        db.CheckConstraint(
            "quantidade > 0",
            name="ck_item_receita_quantidade",
        ),
        db.UniqueConstraint(
            "receita_id",
            "medicamento_id",
            name="uq_receita_medicamento",
        ),
    )

    receita = db.relationship(
        "ReceitaWeb",
        back_populates="itens",
    )

    medicamento = db.relationship("MedicamentoWeb")


def consultas_disponiveis():
    """Devolve as consultas concluídas pelo veterinário autenticado."""

    if current_user.tipo != "MedicoVeterinario":
        return []

    return (
        db.session.execute(
            db.select(Consulta)
            .join(
                Animal,
                Consulta.animal_id == Animal.id,
            )
            .where(
                Consulta.estado == "Concluida",
                Consulta.veterinario_id == current_user.id,
            )
            .order_by(
                Consulta.horario.desc(),
                Consulta.id.desc(),
            )
        )
        .scalars()
        .all()
    )


def medicamentos_disponiveis():
    """Devolve os medicamentos ativos com stock positivo."""

    return (
        db.session.execute(
            db.select(MedicamentoWeb)
            .where(
                MedicamentoWeb.ativo.is_(True),
                MedicamentoWeb.quantidade > 0,
            )
            .order_by(
                MedicamentoWeb.nome,
                MedicamentoWeb.id,
            )
        )
        .scalars()
        .all()
    )


def linhas_formulario():
    """Recupera as linhas dinâmicas enviadas pelo navegador."""

    if request.method != "POST":
        return [
            {
                "medicamento_id": "",
                "quantidade": "",
                "posologia": "",
            }
        ]

    ids = request.form.getlist("medicamento_id")
    quantidades = request.form.getlist("quantidade")
    posologias = request.form.getlist("posologia")

    # O formulário deve enviar uma entrada de cada campo
    # para cada medicamento, respeitando a mesma ordem.
    if not (
        len(ids)
        == len(quantidades)
        == len(posologias)
    ):
        return [
            {
                "medicamento_id": "",
                "quantidade": "",
                "posologia": "",
            }
        ]

    linhas = []

    for indice in range(min(len(ids), MAX_MEDICAMENTOS)):
        linhas.append({
            "medicamento_id": ids[indice],
            "quantidade": quantidades[indice],
            "posologia": posologias[indice],
        })

    return linhas or [
        {
            "medicamento_id": "",
            "quantidade": "",
            "posologia": "",
        }
    ]


def validar_emissao():
    """Valida a consulta e todos os medicamentos prescritos."""

    if current_user.tipo != "MedicoVeterinario":
        abort(
            403,
            description=(
                "A emissão de receitas está reservada "
                "a Médicos Veterinários."
            ),
        )

    consulta_texto = request.form.get(
        "consulta_id", ""
    ).strip()

    if (
        not consulta_texto.isascii()
        or not consulta_texto.isdigit()
    ):
        raise ValueError(
            "Selecione uma consulta válida."
        )

    consulta = db.session.get(
        Consulta,
        int(consulta_texto),
    )

    if (
        consulta is None
        or consulta.estado != "Concluida"
        or consulta.veterinario_id != current_user.id
    ):
        raise ValueError(
            "Só pode emitir receitas para consultas "
            "concluídas por si."
        )

    observacoes = request.form.get(
        "observacoes", ""
    ).strip()

    if len(observacoes) > 5000:
        raise ValueError(
            "As observações são demasiado longas."
        )

    ids = request.form.getlist("medicamento_id")
    quantidades = request.form.getlist("quantidade")
    posologias = request.form.getlist("posologia")

    total = len(ids)

    if not (
        total
        == len(quantidades)
        == len(posologias)
    ):
        raise ValueError(
            "O formulário de medicamentos é inválido."
        )

    if total < 1:
        raise ValueError(
            "Adicione pelo menos um medicamento."
        )

    if total > MAX_MEDICAMENTOS:
        raise ValueError(
            f"Cada receita pode incluir no máximo "
            f"{MAX_MEDICAMENTOS} medicamentos."
        )

    itens = []
    usados = set()

    for indice in range(total):

        identificador = ids[indice].strip()
        quantidade_texto = quantidades[indice].strip()
        posologia = posologias[indice].strip()

        numero_linha = indice + 1

        # Não são aceites linhas incompletas.
        if (
            not identificador
            and not quantidade_texto
            and not posologia
        ):
            raise ValueError(
                f"A linha {numero_linha} está vazia. "
                "Remova-a ou preencha todos os campos."
            )

        if (
            not identificador.isascii()
            or not identificador.isdigit()
        ):
            raise ValueError(
                f"Selecione um medicamento na "
                f"linha {numero_linha}."
            )

        if (
            not quantidade_texto.isascii()
            or not quantidade_texto.isdigit()
        ):
            raise ValueError(
                f"Indique uma quantidade válida "
                f"na linha {numero_linha}."
            )

        medicamento_id = int(identificador)
        quantidade = int(quantidade_texto)

        if quantidade < 1 or quantidade > 1_000_000_000:
            raise ValueError(
                f"A quantidade da linha "
                f"{numero_linha} é inválida."
            )

        if not posologia or len(posologia) > 500:
            raise ValueError(
                f"Indique uma posologia válida "
                f"na linha {numero_linha}."
            )

        # A regra é verificada no servidor,
        # independentemente do JavaScript.
        if medicamento_id in usados:
            raise ValueError(
                "Não pode adicionar o mesmo medicamento "
                "duas vezes na mesma receita."
            )

        usados.add(medicamento_id)

        medicamento = db.session.get(
            MedicamentoWeb,
            medicamento_id,
        )

        if (
            medicamento is None
            or not medicamento.ativo
        ):
            raise ValueError(
                f"O medicamento da linha "
                f"{numero_linha} não está disponível."
            )

        itens.append({
            "medicamento": medicamento,
            "quantidade": quantidade,
            "posologia": posologia,
        })

    return consulta, itens, observacoes


@receitas_paginas.get("/receitas")
@exigir_modulo("receita")
def listar_receitas():
    """Apresenta o histórico de receitas."""

    receitas = (
        db.session.execute(
            db.select(ReceitaWeb)
            .options(
                joinedload(ReceitaWeb.animal),
                joinedload(ReceitaWeb.veterinario),
            )
            .order_by(
                ReceitaWeb.data_emissao.desc(),
                ReceitaWeb.id.desc(),
            )
        )
        .scalars()
        .all()
    )

    return render_template(
        "receitas/lista.html",
        receitas=receitas,
    )


@receitas_paginas.route(
    "/receitas/novo",
    methods=["GET", "POST"],
)
@exigir_modulo("receita")
def nova_receita():
    """Emite uma receita e desconta todo o stock numa transação."""

    if current_user.tipo != "MedicoVeterinario":
        abort(
            403,
            description=(
                "Apenas Médicos Veterinários "
                "podem emitir receitas."
            ),
        )

    if request.method == "POST":

        try:
            consulta, itens, observacoes = validar_emissao()

        except ValueError as erro:
            flash(str(erro), "warning")

        else:
            receita = ReceitaWeb(
                consulta_id=consulta.id,
                animal_id=consulta.animal_id,
                veterinario_id=current_user.id,
                observacoes=observacoes or None,
            )

            try:
                db.session.add(receita)
                db.session.flush()

                for item in itens:

                    medicamento = item["medicamento"]
                    quantidade = item["quantidade"]

                    tabela = MedicamentoWeb.__table__

                    # O desconto é condicional e atómico.
                    # Não pode deixar stock negativo.
                    resultado = db.session.execute(
                        db.update(MedicamentoWeb)
                        .where(
                            tabela.c.id == medicamento.id,
                            tabela.c.ativo.is_(True),
                            tabela.c.quantidade >= quantidade,
                        )
                        .values(
                            quantidade=(
                                tabela.c.quantidade - quantidade
                            )
                        )
                        .returning(
                            tabela.c.quantidade
                        )
                    ).first()

                    if resultado is None:
                        raise ValueError(
                            f"Stock insuficiente para "
                            f"{medicamento.nome}. "
                            "A receita não foi emitida."
                        )

                    stock_final = resultado[0]
                    stock_anterior = (
                        stock_final + quantidade
                    )

                    db.session.add(
                        ItemReceitaWeb(
                            receita_id=receita.id,
                            medicamento_id=medicamento.id,
                            quantidade=quantidade,
                            posologia=item["posologia"],
                        )
                    )

                    db.session.add(
                        MovimentoStockWeb(
                            medicamento_id=medicamento.id,
                            funcionario_id=current_user.id,
                            tipo="Saida",
                            quantidade=quantidade,
                            stock_anterior=stock_anterior,
                            stock_final=stock_final,
                            motivo=(
                                f"Receita #{receita.id} - "
                                f"Animal #{consulta.animal_id}"
                            ),
                        )
                    )

                # Só grava quando todos os medicamentos
                # tiverem sido descontados corretamente.
                db.session.commit()

            except ValueError as erro:
                db.session.rollback()
                flash(str(erro), "warning")

            except SQLAlchemyError:
                db.session.rollback()
                flash(
                    "Não foi possível emitir a receita. "
                    "Nenhum stock foi descontado.",
                    "danger",
                )

            else:
                flash(
                    "Receita emitida e stock "
                    "atualizado com sucesso.",
                    "success",
                )

                return redirect(
                    url_for(
                        "receitas_paginas.detalhe_receita",
                        receita_id=receita.id,
                    )
                )

    return render_template(
        "receitas/novo.html",
        consultas=consultas_disponiveis(),
        medicamentos=medicamentos_disponiveis(),
        linhas=linhas_formulario(),
        max_medicamentos=MAX_MEDICAMENTOS,
    )


@receitas_paginas.get(
    "/receitas/<int:receita_id>"
)
@exigir_modulo("receita")
def detalhe_receita(receita_id):
    """Apresenta uma receita e os medicamentos prescritos."""

    receita = (
        db.session.execute(
            db.select(ReceitaWeb)
            .options(
                joinedload(ReceitaWeb.animal),
                joinedload(ReceitaWeb.veterinario),
                selectinload(ReceitaWeb.itens).joinedload(
                    ItemReceitaWeb.medicamento
                ),
            )
            .where(
                ReceitaWeb.id == receita_id
            )
        )
        .scalar_one_or_none()
    )

    if receita is None:
        abort(404)

    return render_template(
        "receitas/detalhe.html",
        receita=receita,
    )
