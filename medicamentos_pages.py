
"""Gestão web de medicamentos e stock do VetAmigos."""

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
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import joinedload

from extensions import db
from models import Utilizador
from web_permissoes import exigir_modulo


medicamentos_paginas = Blueprint(
    "medicamentos_paginas",
    __name__,
)


class MedicamentoWeb(db.Model):
    """Medicamento registado no inventário web."""

    __tablename__ = "medicamento_web"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    nome = db.Column(
        db.String(150),
        nullable=False,
        unique=True,
    )

    apresentacao = db.Column(
        db.String(100),
        nullable=False,
    )

    unidade = db.Column(
        db.String(30),
        nullable=False,
        default="unidades",
    )

    quantidade = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    stock_minimo = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    ativo = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    observacoes = db.Column(
        db.Text,
        nullable=True,
    )

    __table_args__ = (
        db.CheckConstraint(
            "quantidade >= 0",
            name="ck_medicamento_stock_nao_negativo",
        ),
        db.CheckConstraint(
            "stock_minimo >= 0",
            name="ck_medicamento_minimo_nao_negativo",
        ),
    )

    movimentos = db.relationship(
        "MovimentoStockWeb",
        back_populates="medicamento",
        order_by="MovimentoStockWeb.id.desc()",
    )

    @property
    def stock_baixo(self):
        return self.quantidade <= self.stock_minimo


class MovimentoStockWeb(db.Model):
    """Histórico de entradas e saídas de medicamentos."""

    __tablename__ = "movimento_stock_web"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    medicamento_id = db.Column(
        db.Integer,
        db.ForeignKey("medicamento_web.id"),
        nullable=False,
    )

    funcionario_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id"),
        nullable=False,
    )

    tipo = db.Column(
        db.String(10),
        nullable=False,
    )

    quantidade = db.Column(
        db.Integer,
        nullable=False,
    )

    stock_anterior = db.Column(
        db.Integer,
        nullable=False,
    )

    stock_final = db.Column(
        db.Integer,
        nullable=False,
    )

    motivo = db.Column(
        db.String(300),
        nullable=False,
    )

    data_movimento = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
    )

    __table_args__ = (
        db.CheckConstraint(
            "tipo IN ('Entrada', 'Saida')",
            name="ck_movimento_tipo",
        ),
        db.CheckConstraint(
            "quantidade > 0",
            name="ck_movimento_quantidade",
        ),
        db.CheckConstraint(
            "stock_anterior >= 0 AND stock_final >= 0",
            name="ck_movimento_stock",
        ),
    )

    medicamento = db.relationship(
        "MedicamentoWeb",
        back_populates="movimentos",
    )

    funcionario = db.relationship("Utilizador")


def inteiro_nao_negativo(valor, campo):
    """Valida quantidades inteiras não negativas."""

    valor = str(valor).strip()

    if not valor or not valor.isascii() or not valor.isdigit():
        raise ValueError(
            f"{campo} deve ser um número inteiro não negativo."
        )

    numero = int(valor)

    if numero > 1_000_000_000:
        raise ValueError(
            f"{campo} ultrapassa o limite permitido."
        )

    return numero


def validar_medicamento():
    """Lê e valida os dados de um medicamento."""

    nome = request.form.get("nome", "").strip()
    apresentacao = request.form.get("apresentacao", "").strip()
    unidade = request.form.get("unidade", "").strip()
    observacoes = request.form.get("observacoes", "").strip()

    if not nome or len(nome) > 150:
        raise ValueError(
            "Indique um nome com até 150 caracteres."
        )

    if not apresentacao or len(apresentacao) > 100:
        raise ValueError(
            "Indique uma apresentação com até 100 caracteres."
        )

    if unidade not in ("unidades", "comprimidos", "frascos", "ampolas"):
        raise ValueError("Selecione uma unidade válida.")

    if len(observacoes) > 5000:
        raise ValueError("As observações são demasiado longas.")

    stock_minimo = inteiro_nao_negativo(
        request.form.get("stock_minimo", ""),
        "Stock mínimo",
    )

    return {
        "nome": nome,
        "apresentacao": apresentacao,
        "unidade": unidade,
        "stock_minimo": stock_minimo,
        "observacoes": observacoes or None,
    }


@medicamentos_paginas.get("/medicamentos")
@exigir_modulo("medicamento")
def listar_medicamentos():
    """Lista e pesquisa medicamentos do inventário."""

    pesquisa = request.args.get("q", "").strip()
    mostrar = request.args.get("mostrar", "ativos")

    consulta = db.select(MedicamentoWeb)

    if mostrar != "todos":
        consulta = consulta.where(
            MedicamentoWeb.ativo.is_(True)
        )

    if pesquisa:
        consulta = consulta.where(
            MedicamentoWeb.nome.ilike(f"%{pesquisa}%")
        )

    consulta = consulta.order_by(
        MedicamentoWeb.nome,
        MedicamentoWeb.id,
    )

    medicamentos = db.session.execute(
        consulta
    ).scalars().all()

    return render_template(
        "medicamentos/lista.html",
        medicamentos=medicamentos,
        pesquisa=pesquisa,
        mostrar=mostrar,
    )


@medicamentos_paginas.route(
    "/medicamentos/novo",
    methods=["GET", "POST"],
)
@exigir_modulo("medicamento")
def novo_medicamento():
    """Cria um medicamento no inventário."""

    if request.method == "POST":

        try:
            dados = validar_medicamento()

        except ValueError as erro:
            flash(str(erro), "warning")

        else:
            existente = db.session.execute(
                db.select(MedicamentoWeb).where(
                    db.func.lower(MedicamentoWeb.nome)
                    == dados["nome"].lower()
                )
            ).scalar_one_or_none()

            if existente:
                flash(
                    "Já existe um medicamento com esse nome.",
                    "warning",
                )

            else:
                medicamento = MedicamentoWeb(
                    **dados,
                    quantidade=0,
                    ativo=True,
                )

                try:
                    db.session.add(medicamento)
                    db.session.commit()

                except IntegrityError:
                    db.session.rollback()
                    flash(
                        "Não foi possível criar o medicamento.",
                        "danger",
                    )

                else:
                    flash(
                        "Medicamento registado com sucesso.",
                        "success",
                    )

                    return redirect(
                        url_for(
                            "medicamentos_paginas.detalhe_medicamento",
                            medicamento_id=medicamento.id,
                        )
                    )

    return render_template(
        "medicamentos/formulario.html",
        medicamento=None,
        titulo="Novo medicamento",
    )


@medicamentos_paginas.get(
    "/medicamentos/<int:medicamento_id>"
)
@exigir_modulo("medicamento")
def detalhe_medicamento(medicamento_id):
    """Mostra o medicamento e o histórico de movimentos."""

    medicamento = db.get_or_404(
        MedicamentoWeb,
        medicamento_id,
    )

    movimentos = db.session.execute(
        db.select(MovimentoStockWeb)
        .options(joinedload(MovimentoStockWeb.funcionario))
        .where(
            MovimentoStockWeb.medicamento_id == medicamento.id
        )
        .order_by(
            MovimentoStockWeb.data_movimento.desc(),
            MovimentoStockWeb.id.desc(),
        )
    ).scalars().all()

    return render_template(
        "medicamentos/detalhe.html",
        medicamento=medicamento,
        movimentos=movimentos,
    )


@medicamentos_paginas.route(
    "/medicamentos/<int:medicamento_id>/editar",
    methods=["GET", "POST"],
)
@exigir_modulo("medicamento")
def editar_medicamento(medicamento_id):
    """Edita os dados sem modificar diretamente o stock."""

    medicamento = db.get_or_404(
        MedicamentoWeb,
        medicamento_id,
    )

    if not medicamento.ativo:
        abort(
            403,
            description="Não é possível editar um medicamento arquivado.",
        )

    if request.method == "POST":

        try:
            dados = validar_medicamento()

        except ValueError as erro:
            flash(str(erro), "warning")

        else:
            existente = db.session.execute(
                db.select(MedicamentoWeb).where(
                    db.func.lower(MedicamentoWeb.nome)
                    == dados["nome"].lower(),
                    MedicamentoWeb.id != medicamento.id,
                )
            ).scalar_one_or_none()

            if existente:
                flash(
                    "O nome já pertence a outro medicamento.",
                    "warning",
                )

            else:
                for campo, valor in dados.items():
                    setattr(medicamento, campo, valor)

                try:
                    db.session.commit()

                except IntegrityError:
                    db.session.rollback()
                    flash(
                        "Não foi possível atualizar o medicamento.",
                        "danger",
                    )

                else:
                    flash(
                        "Medicamento atualizado com sucesso.",
                        "success",
                    )

                    return redirect(
                        url_for(
                            "medicamentos_paginas.detalhe_medicamento",
                            medicamento_id=medicamento.id,
                        )
                    )

    return render_template(
        "medicamentos/formulario.html",
        medicamento=medicamento,
        titulo="Editar medicamento",
    )


@medicamentos_paginas.route(
    "/medicamentos/<int:medicamento_id>/movimento",
    methods=["GET", "POST"],
)
@exigir_modulo("medicamento")
def registar_movimento(medicamento_id):
    """Regista uma entrada ou saída, sem permitir stock negativo."""

    medicamento = db.get_or_404(
        MedicamentoWeb,
        medicamento_id,
    )

    if not medicamento.ativo:
        abort(
            403,
            description="O medicamento está arquivado.",
        )

    if request.method == "POST":

        tipo = request.form.get("tipo", "").strip()
        motivo = request.form.get("motivo", "").strip()

        try:
            quantidade = inteiro_nao_negativo(
                request.form.get("quantidade", ""),
                "Quantidade",
            )

            if quantidade == 0:
                raise ValueError(
                    "A quantidade deve ser superior a zero."
                )

            if tipo not in ("Entrada", "Saida"):
                raise ValueError(
                    "Selecione Entrada ou Saída."
                )

            if not motivo or len(motivo) > 300:
                raise ValueError(
                    "Indique um motivo com até 300 caracteres."
                )

        except ValueError as erro:
            flash(str(erro), "warning")

        else:
            # A atualização condicional impede que duas saídas
            # concorrentes consumam o mesmo stock.
            tabela = MedicamentoWeb.__table__

            condicoes = [
                tabela.c.id == medicamento_id,
                tabela.c.ativo.is_(True),
            ]

            if tipo == "Saida":
                condicoes.append(
                    tabela.c.quantidade >= quantidade
                )

            variacao = (
                quantidade if tipo == "Entrada" else -quantidade
            )

            try:
                resultado = db.session.execute(
                    db.update(MedicamentoWeb)
                    .where(*condicoes)
                    .values(
                        quantidade=(
                            tabela.c.quantidade + variacao
                        )
                    )
                    .returning(
                        tabela.c.quantidade
                    )
                ).first()

                if resultado is None:
                    db.session.rollback()
                    flash(
                        "Stock insuficiente ou medicamento indisponível.",
                        "warning",
                    )

                else:
                    stock_final = resultado[0]
                    stock_anterior = stock_final - variacao

                    movimento = MovimentoStockWeb(
                        medicamento_id=medicamento_id,
                        funcionario_id=current_user.id,
                        tipo=tipo,
                        quantidade=quantidade,
                        stock_anterior=stock_anterior,
                        stock_final=stock_final,
                        motivo=motivo,
                    )

                    db.session.add(movimento)
                    db.session.commit()

                    flash(
                        "Movimento de stock registado com sucesso.",
                        "success",
                    )

                    return redirect(
                        url_for(
                            "medicamentos_paginas.detalhe_medicamento",
                            medicamento_id=medicamento_id,
                        )
                    )

            except SQLAlchemyError:
                db.session.rollback()
                flash(
                    "Não foi possível registar o movimento.",
                    "danger",
                )

    return render_template(
        "medicamentos/movimento.html",
        medicamento=medicamento,
    )


@medicamentos_paginas.post(
    "/medicamentos/<int:medicamento_id>/estado"
)
@exigir_modulo("medicamento")
def alterar_estado(medicamento_id):
    """Arquiva ou reativa um medicamento."""

    medicamento = db.get_or_404(
        MedicamentoWeb,
        medicamento_id,
    )

    if medicamento.ativo and medicamento.quantidade > 0:
        flash(
            "Não é possível arquivar um medicamento "
            "com stock disponível. Regularize primeiro as existências.",
            "warning",
        )

    else:
        medicamento.ativo = not medicamento.ativo

        try:
            db.session.commit()

        except SQLAlchemyError:
            db.session.rollback()
            flash(
                "Não foi possível alterar o estado.",
                "danger",
            )

        else:
            flash(
                "Estado do medicamento atualizado.",
                "success",
            )

    return redirect(
        url_for(
            "medicamentos_paginas.detalhe_medicamento",
            medicamento_id=medicamento_id,
        )
    )
