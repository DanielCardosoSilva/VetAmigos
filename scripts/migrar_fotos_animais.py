
"""Migração da coluna foto dos animais para bases SQLite existentes.

Executar uma vez, com o servidor Flask parado:

    python scripts/migrar_fotos_animais.py

O script:
- identifica a base SQLite configurada no VetAmigos;
- verifica se a coluna foto já existe;
- cria um backup antes de alterar a estrutura;
- adiciona a coluna foto com valor padrão;
- preserva todos os registos de animais.
"""

import sqlite3
import sys

from datetime import datetime
from pathlib import Path


RAIZ_PROJETO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_PROJETO))

from app import app
from extensions import db


def migrar():
    with app.app_context():

        if db.engine.dialect.name != "sqlite":
            raise RuntimeError(
                "Esta migração destina-se apenas a SQLite."
            )

        caminho_configurado = db.engine.url.database

        if not caminho_configurado:
            raise RuntimeError(
                "Não foi encontrado o caminho da base SQLite."
            )

        caminho_bd = Path(caminho_configurado).resolve()

        if not caminho_bd.is_file():
            raise RuntimeError(
                f"A base de dados não existe: {caminho_bd}"
            )

        # Evitar ligações pendentes da sessão SQLAlchemy.
        db.session.remove()

        with sqlite3.connect(str(caminho_bd)) as ligacao:

            tabelas = {
                linha[0]
                for linha in ligacao.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type = 'table'"
                )
            }

            if "animal" not in tabelas:
                raise RuntimeError(
                    "A tabela animal não foi encontrada."
                )

            colunas = {
                linha[1]
                for linha in ligacao.execute(
                    "PRAGMA table_info(animal)"
                )
            }

            if "foto" in colunas:
                print(
                    "A coluna foto já existe. "
                    "Nenhuma migração é necessária."
                )
                return

            pasta_backups = (
                Path(app.instance_path) / "backups"
            )

            pasta_backups.mkdir(
                parents=True,
                exist_ok=True,
            )

            instante = datetime.now().strftime(
                "%Y%m%d_%H%M%S_%f"
            )

            caminho_backup = (
                pasta_backups
                / f"animais_antes_fotos_{instante}.db"
            )

            with sqlite3.connect(
                str(caminho_backup)
            ) as destino:
                ligacao.backup(destino)

            print(f"Backup criado: {caminho_backup}")

            try:
                ligacao.execute(
                    "ALTER TABLE animal "
                    "ADD COLUMN foto VARCHAR(255) "
                    "NOT NULL DEFAULT 'default_animal.png'"
                )

                ligacao.commit()

            except sqlite3.Error:
                ligacao.rollback()
                raise

            colunas_finais = {
                linha[1]
                for linha in ligacao.execute(
                    "PRAGMA table_info(animal)"
                )
            }

            if "foto" not in colunas_finais:
                raise RuntimeError(
                    "A coluna foto não foi criada."
                )

            total_animais = ligacao.execute(
                "SELECT COUNT(*) FROM animal"
            ).fetchone()[0]

            print("Coluna foto adicionada.")
            print("Animais preservados:", total_animais)
            print("MIGRAÇÃO DE FOTOGRAFIAS CONCLUÍDA!")


if __name__ == "__main__":
    migrar()
