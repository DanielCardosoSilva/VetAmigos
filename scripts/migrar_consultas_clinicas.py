
"""Migração dos campos clínicos das consultas web VetAmigos.

Preserva os registos existentes e cria um backup SQLite
antes de modificar a estrutura da base de dados.
"""

import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import inspect, text


RAIZ = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(RAIZ))

from app import app
from extensions import db


CAMPOS_NOVOS = {
    "veterinario_id": "INTEGER",
    "sumario": "TEXT",
    "peso_registado": "FLOAT",
    "data_conclusao": "DATETIME",
}


def criar_backup():
    """Cria uma cópia consistente da base SQLite."""

    if db.engine.dialect.name != "sqlite":
        raise RuntimeError(
            "Esta migração só suporta bases SQLite."
        )

    caminho = db.engine.url.database

    if not caminho:
        raise RuntimeError(
            "Não foi possível localizar a base de dados."
        )

    origem = Path(caminho).resolve()

    if not origem.is_file():
        raise RuntimeError(
            "A base de dados SQLite não foi encontrada."
        )

    pasta = RAIZ / "instance" / "backups"
    pasta.mkdir(parents=True, exist_ok=True)

    instante = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    destino = pasta / (
        f"consultas_clinicas_{instante}.db"
    )

    with sqlite3.connect(str(origem)) as bd_origem:
        with sqlite3.connect(str(destino)) as bd_destino:
            bd_origem.backup(bd_destino)

    print("Backup criado:", destino)


def migrar():
    """Acrescenta apenas os campos ainda inexistentes."""

    with app.app_context():

        inspetor = inspect(db.engine)

        if not inspetor.has_table("consulta"):
            raise RuntimeError(
                "A tabela consulta não existe."
            )

        existentes = {
            coluna["name"]
            for coluna in inspetor.get_columns("consulta")
        }

        em_falta = {
            nome: definicao
            for nome, definicao in CAMPOS_NOVOS.items()
            if nome not in existentes
        }

        if not em_falta:
            print(
                "Todos os campos clínicos já existem."
            )
            print("Nenhuma alteração necessária.")
            return

        criar_backup()

        with db.engine.begin() as ligacao:

            for nome, definicao in em_falta.items():

                # Nomes e tipos vêm apenas da constante
                # interna CAMPOS_NOVOS.
                comando = (
                    f"ALTER TABLE consulta "
                    f"ADD COLUMN {nome} {definicao}"
                )

                ligacao.execute(text(comando))

                print("Coluna adicionada:", nome)

        finais = [
            coluna["name"]
            for coluna in inspect(db.engine).get_columns(
                "consulta"
            )
        ]

        total = db.session.execute(
            text("SELECT COUNT(*) FROM consulta")
        ).scalar_one()

        print()
        print("Colunas atuais:", finais)
        print("Consultas preservadas:", total)
        print()
        print("MIGRACAO CLINICA CONCLUIDA")


if __name__ == "__main__":
    migrar()
