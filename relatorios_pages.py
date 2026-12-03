
"""Relatórios administrativos da aplicação web VetAmigos."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from flask import Blueprint, render_template
from sqlalchemy import func

from extensions import db
from models import Animal, Cliente, Consulta, Utilizador
from vacinas_pages import RegistoVacina
from medicamentos_pages import MedicamentoWeb
from receitas_pages import ReceitaWeb
from faturas_pages import FaturaWeb
from web_permissoes import exigir_modulo


relatorios_paginas = Blueprint("relatorios_paginas", __name__)


def contar(modelo, *condicoes):
    """Conta registos de uma tabela com filtros opcionais."""

    consulta = db.select(func.count()).select_from(modelo)

    if condicoes:
        consulta = consulta.where(*condicoes)

    return db.session.execute(consulta).scalar_one()


def calcular_faturacao_mensal():
    """Agrupa documentos internos por mês, em cêntimos."""

    documentos = db.session.execute(
        db.select(
            FaturaWeb.data_emissao,
            FaturaWeb.total_centimos,
        )
        .order_by(FaturaWeb.data_emissao)
    ).all()

    totais = defaultdict(int)

    for emissao, centimos in documentos:
        if emissao is None:
            continue

        mes = emissao.strftime("%Y-%m")
        totais[mes] += centimos or 0

    return [
        {
            "mes": mes,
            "total": Decimal(total) / Decimal("100"),
        }
        for mes, total in sorted(
            totais.items(),
            reverse=True,
        )
    ]


@relatorios_paginas.get("/relatorios")
@exigir_modulo("relatorio")
def painel_relatorios():
    """Apresenta os principais indicadores da clínica."""

    hoje = date.today()
    limite_proximas = hoje + timedelta(days=30)

    indicadores = {
        "clientes": contar(Cliente),
        "animais": contar(Animal),
        "animais_ativos": contar(
            Animal,
            Animal.ativo.is_(True),
        ),
        "funcionarios_ativos": contar(
            Utilizador,
            Utilizador.ativo.is_(True),
        ),
        "consultas": contar(Consulta),
        "consultas_agendadas": contar(
            Consulta,
            Consulta.estado == "Agendada",
        ),
        "consultas_concluidas": contar(
            Consulta,
            Consulta.estado == "Concluida",
        ),
        "consultas_canceladas": contar(
            Consulta,
            Consulta.estado == "Cancelada",
        ),
        "vacinacoes": contar(RegistoVacina),
        "receitas": contar(ReceitaWeb),
        "documentos": contar(FaturaWeb),
        "medicamentos_ativos": contar(
            MedicamentoWeb,
            MedicamentoWeb.ativo.is_(True),
        ),
    }

    medicamentos_stock_baixo = db.session.execute(
        db.select(MedicamentoWeb)
        .where(
            MedicamentoWeb.ativo.is_(True),
            MedicamentoWeb.quantidade
            <= MedicamentoWeb.stock_minimo,
        )
        .order_by(
            MedicamentoWeb.quantidade,
            MedicamentoWeb.nome,
        )
    ).scalars().all()

    vacinas_proximas = db.session.execute(
        db.select(RegistoVacina)
        .where(
            RegistoVacina.proxima_dose.is_not(None),
            RegistoVacina.proxima_dose <= limite_proximas,
        )
        .order_by(
            RegistoVacina.proxima_dose,
            RegistoVacina.id,
        )
    ).scalars().all()

    consultas_recentes = db.session.execute(
        db.select(Consulta)
        .order_by(
            Consulta.horario.desc(),
            Consulta.id.desc(),
        )
        .limit(10)
    ).scalars().all()

    documentos_recentes = db.session.execute(
        db.select(FaturaWeb)
        .order_by(
            FaturaWeb.data_emissao.desc(),
            FaturaWeb.id.desc(),
        )
        .limit(10)
    ).scalars().all()

    faturacao_centimos = (
        db.session.execute(
            db.select(
                func.coalesce(
                    func.sum(FaturaWeb.total_centimos),
                    0,
                )
            )
        ).scalar_one()
    )

    faturacao_total = (
        Decimal(int(faturacao_centimos))
        / Decimal("100")
    )

    faturacao_mensal = calcular_faturacao_mensal()

    return render_template(
        "relatorios/painel.html",
        indicadores=indicadores,
        medicamentos_stock_baixo=medicamentos_stock_baixo,
        vacinas_proximas=vacinas_proximas,
        consultas_recentes=consultas_recentes,
        documentos_recentes=documentos_recentes,
        faturacao_total=faturacao_total,
        faturacao_mensal=faturacao_mensal,
        hoje=hoje,
    )
