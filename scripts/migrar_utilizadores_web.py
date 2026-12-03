
"""Migração segura das contas web do VetAmigos.

Acrescenta os campos de perfil e estado às contas existentes.
Não atribui automaticamente privilégios administrativos.
"""

import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import inspect, text


RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app import app
from extensions import db


def criar_backup_sqlite():
    """Cria uma cópia consistente da base SQLite antes da migração."""

    if db.engine.dialect.name != "sqlite":
        raise RuntimeError(
            "Esta migração foi preparada apenas para SQLite."
        )

    caminho = db.engine.url.database

    if not caminho:
        raise RuntimeError(
            "Não foi possível identificar o ficheiro SQLite."
        )

    origem = Path(caminho).resolve()

    if not origem.is_file():
        raise RuntimeError(
            f"Base de dados não encontrada: {origem}"
        )

    pasta_backups = RAIZ / "instance" / "backups"
    pasta_backups.mkdir(parents=True, exist_ok=True)

    data = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    destino = pasta_backups / (
        f"vetamigos_antes_perfis_{data}.db"
    )

    with sqlite3.connect(str(origem)) as ligacao_origem:
        with sqlite3.connect(str(destino)) as ligacao_destino:
            ligacao_origem.backup(ligacao_destino)

    print("Backup criado em:", destino)
    return destino


def migrar():
    """Adiciona os campos necessários sem alterar contas existentes."""

    with app.app_context():

        inspetor = inspect(db.engine)

        if not inspetor.has_table("utilizadores"):
            raise RuntimeError(
                "A tabela utilizadores não existe."
            )

        colunas = {
            coluna["name"]
            for coluna in inspetor.get_columns("utilizadores")
        }

        necessarias = {"tipo", "ativo"}

        em_falta = necessarias - colunas

        if not em_falta:
            print("A estrutura já está atualizada.")
            print("Nenhuma migração necessária.")
            return

        criar_backup_sqlite()

        with db.engine.begin() as ligacao:

            if "tipo" in em_falta:
                ligacao.execute(
                    text(
                        "ALTER TABLE utilizadores "
                        "ADD COLUMN tipo VARCHAR(30)"
                    )
                )

                print("Coluna 'tipo' adicionada.")

            if "ativo" in em_falta:
                ligacao.execute(
                    text(
                        "ALTER TABLE utilizadores "
                        "ADD COLUMN ativo BOOLEAN NOT NULL DEFAULT 0"
                    )
                )

                print("Coluna 'ativo' adicionada.")

        colunas_finais = {
            coluna["name"]
            for coluna in inspect(db.engine).get_columns(
                "utilizadores"
            )
        }

        print("\nColunas atuais:")
        print(sorted(colunas_finais))

        resultado = db.session.execute(
            text("SELECT COUNT(*) FROM utilizadores")
        ).scalar_one()

        print("\nContas preservadas:", resultado)

        print(
            "\nMigração concluída sem atribuir "
            "permissões às contas existentes."
        )


if __name__ == "__main__":
    migrar()
