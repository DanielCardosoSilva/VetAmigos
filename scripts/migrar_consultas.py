
"""Adiciona a coluna motivo à tabela consulta, se necessário."""

import sys
from pathlib import Path

from sqlalchemy import inspect, text

# Permite executar o script a partir da pasta scripts.
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app import app
from extensions import db


def migrar_consultas():
    """Atualiza a tabela sem eliminar os dados existentes."""

    with app.app_context():
        inspetor = inspect(db.engine)

        if not inspetor.has_table("consulta"):
            print("A tabela consulta não existe.")
            return

        colunas = {
            coluna["name"]
            for coluna in inspetor.get_columns("consulta")
        }

        if "motivo" in colunas:
            print("A coluna motivo já existe. Nenhuma alteração necessária.")
            return

        with db.engine.begin() as ligacao:
            ligacao.execute(
                text("ALTER TABLE consulta ADD COLUMN motivo TEXT")
            )

        print("Migração concluída: coluna motivo adicionada.")


if __name__ == "__main__":
    migrar_consultas()
