
"""Faturação interna da clínica VetAmigos.

Relaciona consultas, clientes e medicamentos prescritos.
Não efetua movimentos de stock nem emite documentos fiscais.
"""

from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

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
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import joinedload, selectinload

from extensions import db
from models import Animal, Cliente, Consulta, Utilizador
from receitas_pages import ReceitaWeb, ItemReceitaWeb
from web_permissoes import exigir_modulo


faturas_paginas = Blueprint("faturas_paginas", __name__)


class FaturaWeb(db.Model):
    """Documento interno de faturação associado a uma consulta."""

    __tablename__ = "fatura_web"

    id = db.Column(db.Integer, primary_key=True)

    consulta_id = db.Column(
        db.Integer,
        db.ForeignKey("consulta.id"),
        nullable=False,
        unique=True,
    )

    cliente_id = db.Column(
        db.Integer,
        db.ForeignKey("cliente.id"),
        nullable=False,
    )

    funcionario_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id"),
        nullable=False,
    )

    data_emissao = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
    )

    total_centimos = db.Column(
        db.Integer,
        nullable=False,
    )

    __table_args__ = (
        db.CheckConstraint(
            "total_centimos >= 0",
            name="ck_fatura_total",
        ),
    )

    consulta = db.relationship("Consulta")
    cliente = db.relationship("Cliente")
    funcionario = db.relationship("Utilizador")

    linhas = db.relationship(
        "LinhaFaturaWeb",
        back_populates="fatura",
        order_by="LinhaFaturaWeb.id",
    )

    @property
    def total_euros(self):
        return Decimal(self.total_centimos) / Decimal("100")


class LinhaFaturaWeb(db.Model):
    """Linha e preço histórico de um documento de faturação."""

    __tablename__ = "linha_fatura_web"

    id = db.Column(db.Integer, primary_key=True)

    fatura_id = db.Column(
        db.Integer,
        db.ForeignKey("fatura_web.id"),
        nullable=False,
    )

    item_receita_id = db.Column(
        db.Integer,
        db.ForeignKey("item_receita_web.id"),
        nullable=True,
    )

    descricao = db.Column(
        db.String(300),
        nullable=False,
    )

    quantidade = db.Column(
        db.Integer,
        nullable=False,
    )

    preco_unitario_centimos = db.Column(
        db.Integer,
        nullable=False,
    )

    subtotal_centimos = db.Column(
        db.Integer,
        nullable=False,
    )

    __table_args__ = (
        db.CheckConstraint(
            "quantidade > 0",
            name="ck_linha_fatura_quantidade",
        ),
        db.CheckConstraint(
            "preco_unitario_centimos >= 0",
            name="ck_linha_fatura_preco",
        ),
        db.CheckConstraint(
            "subtotal_centimos >= 0",
            name="ck_linha_fatura_subtotal",
        ),
    )

    fatura = db.relationship(
        "FaturaWeb",
        back_populates="linhas",
    )

    @property
    def preco_euros(self):
        return (
            Decimal(self.preco_unitario_centimos)
            / Decimal("100")
        )

    @property
    def subtotal_euros(self):
        return Decimal(self.subtotal_centimos) / Decimal("100")


def para_centimos(valor, descricao):
    """Converte valores monetários não negativos em cêntimos."""

    texto = str(valor).strip().replace(",", ".")

    if not texto:
        raise ValueError(f"Indique o preço de {descricao}.")

    try:
        numero = Decimal(texto)
    except InvalidOperation:
        raise ValueError(
            f"O preço de {descricao} é inválido."
        ) from None

    if not numero.is_finite():
        raise ValueError(
            f"O preço de {descricao} é inválido."
        )

    if numero < 0 or numero > Decimal("999999.99"):
        raise ValueError(
            f"O preço de {descricao} está fora dos limites."
        )

    arredondado = numero.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    if numero != arredondado:
        raise ValueError(
            f"O preço de {descricao} deve ter "
            "no máximo duas casas decimais."
        )

    return int(arredondado * 100)


def obter_itens_receitas(consulta_id):
    """Obtém os medicamentos de todas as receitas da consulta."""

    return (
        db.session.execute(
            db.select(ItemReceitaWeb)
            .join(
                ReceitaWeb,
                ItemReceitaWeb.receita_id == ReceitaWeb.id,
            )
            .options(joinedload(ItemReceitaWeb.medicamento))
            .where(ReceitaWeb.consulta_id == consulta_id)
            .order_by(
                ReceitaWeb.id,
                ItemReceitaWeb.id,
            )
        )
        .scalars()
        .all()
    )


def consulta_elegivel(consulta):
    """Confirma se a consulta pode originar faturação."""

    return bool(
        consulta is not None
        and consulta.estado == "Concluida"
        and consulta.animal is not None
        and consulta.animal.dono is not None
        and consulta.custo is not None
    )


def consultas_disponiveis():
    """Devolve consultas concluídas ainda não faturadas."""

    consultas = (
        db.session.execute(
            db.select(Consulta)
            .options(
                joinedload(Consulta.animal).joinedload(Animal.dono)
            )
            .where(Consulta.estado == "Concluida")
            .order_by(Consulta.horario.desc(), Consulta.id.desc())
        )
        .scalars()
        .all()
    )

    faturadas = set(
        db.session.execute(
            db.select(FaturaWeb.consulta_id)
        ).scalars().all()
    )

    return [
        consulta
        for consulta in consultas
        if consulta_elegivel(consulta)
        and consulta.id not in faturadas
    ]


@faturas_paginas.get("/faturas")
@exigir_modulo("fatura")
def listar_faturas():
    """Lista documentos internos de faturação."""

    faturas = (
        db.session.execute(
            db.select(FaturaWeb)
            .options(
                joinedload(FaturaWeb.cliente),
                joinedload(FaturaWeb.consulta)
                .joinedload(Consulta.animal),
            )
            .order_by(
                FaturaWeb.data_emissao.desc(),
                FaturaWeb.id.desc(),
            )
        )
        .scalars()
        .all()
    )

    return render_template(
        "faturas/lista.html",
        faturas=faturas,
    )


@faturas_paginas.route(
    "/faturas/nova",
    methods=["GET", "POST"],
)
@exigir_modulo("fatura")
def nova_fatura():
    """Prepara e emite um documento interno de faturação."""

    elegiveis = consultas_disponiveis()

    consulta_id = (
        request.form.get("consulta_id", type=int)
        if request.method == "POST"
        else request.args.get("consulta_id", type=int)
    )

    consulta = (
        db.session.get(Consulta, consulta_id)
        if consulta_id is not None
        else None
    )

    if consulta is not None:

        if not consulta_elegivel(consulta):
            abort(
                400,
                description=(
                    "A consulta ainda não reúne as condições "
                    "necessárias para faturação."
                ),
            )

        ja_existe = db.session.execute(
            db.select(FaturaWeb.id)
            .where(FaturaWeb.consulta_id == consulta.id)
        ).first()

        if ja_existe:
            flash(
                "Esta consulta já foi faturada.",
                "warning",
            )
            return redirect(
                url_for("faturas_paginas.listar_faturas")
            )

    itens = (
        obter_itens_receitas(consulta.id)
        if consulta is not None
        else []
    )

    if request.method == "POST":

        if consulta is None:
            flash(
                "Selecione uma consulta válida.",
                "warning",
            )

        else:
            try:
                custo_consulta = para_centimos(
                    consulta.custo,
                    "consulta",
                )

                linhas = [{
                    "descricao": (
                        f"Consulta veterinária #{consulta.id}"
                    ),
                    "quantidade": 1,
                    "preco_unitario_centimos": custo_consulta,
                    "subtotal_centimos": custo_consulta,
                    "item_receita_id": None,
                }]

                total = custo_consulta

                for item in itens:
                    preco = para_centimos(
                        request.form.get(
                            f"preco_item_{item.id}", ""
                        ),
                        item.medicamento.nome,
                    )

                    subtotal = preco * item.quantidade

                    linhas.append({
                        "descricao": (
                            f"{item.medicamento.nome} — "
                            f"{item.medicamento.apresentacao}"
                        )[:300],
                        "quantidade": item.quantidade,
                        "preco_unitario_centimos": preco,
                        "subtotal_centimos": subtotal,
                        "item_receita_id": item.id,
                    })

                    total += subtotal

                if total > 2_000_000_000:
                    raise ValueError(
                        "O total ultrapassa o limite permitido."
                    )

            except ValueError as erro:
                flash(str(erro), "warning")

            else:
                documento = FaturaWeb(
                    consulta_id=consulta.id,
                    cliente_id=consulta.animal.cliente_id,
                    funcionario_id=current_user.id,
                    total_centimos=total,
                )

                try:
                    db.session.add(documento)
                    db.session.flush()

                    for dados in linhas:
                        db.session.add(
                            LinhaFaturaWeb(
                                fatura_id=documento.id,
                                **dados,
                            )
                        )

                    db.session.commit()

                except IntegrityError:
                    db.session.rollback()
                    flash(
                        "A consulta já foi faturada "
                        "ou existe um conflito de dados.",
                        "warning",
                    )

                except SQLAlchemyError:
                    db.session.rollback()
                    flash(
                        "Não foi possível guardar o documento.",
                        "danger",
                    )

                else:
                    flash(
                        "Documento de faturação registado "
                        "com sucesso.",
                        "success",
                    )

                    return redirect(
                        url_for(
                            "faturas_paginas.detalhe_fatura",
                            fatura_id=documento.id,
                        )
                    )

    return render_template(
        "faturas/nova.html",
        consultas=elegiveis,
        consulta=consulta,
        itens=itens,
    )


@faturas_paginas.get("/faturas/<int:fatura_id>")
@exigir_modulo("fatura")
def detalhe_fatura(fatura_id):
    """Apresenta o documento e os seus valores históricos."""

    fatura = (
        db.session.execute(
            db.select(FaturaWeb)
            .options(
                joinedload(FaturaWeb.cliente),
                joinedload(FaturaWeb.funcionario),
                joinedload(FaturaWeb.consulta)
                .joinedload(Consulta.animal),
                selectinload(FaturaWeb.linhas),
            )
            .where(FaturaWeb.id == fatura_id)
        )
        .scalar_one_or_none()
    )

    if fatura is None:
        abort(404)

    return render_template(
        "faturas/detalhe.html",
        fatura=fatura,
    )
