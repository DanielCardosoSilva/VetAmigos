
"""Recuperação administrativa local de uma conta web antiga.

Só pode ser utilizada se existirem contas, mas nenhum
Proprietário estiver configurado nesta base de dados.

Exige acesso local e a palavra-passe da conta existente.
"""

import sys

from getpass import getpass
from pathlib import Path


RAIZ = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(RAIZ))

from app import app
from extensions import db
from models import Utilizador


def executar():
    """Valida uma conta existente antes de a promover."""

    with app.app_context():

        total_contas = (
            db.session.query(Utilizador)
            .count()
        )

        total_proprietarios = (
            db.session.query(Utilizador)
            .filter_by(tipo="Proprietario")
            .count()
        )

        if total_contas == 0:
            print(
                "Base de dados sem contas. "
                "Crie o primeiro Proprietário em /registo."
            )
            return

        if total_proprietarios > 0:
            print(
                "Já existe um Proprietário. "
                "A recuperação não é permitida."
            )
            return

        email = input(
            "Email da conta web existente: "
        ).strip().lower()

        conta = (
            db.session.query(Utilizador)
            .filter_by(email=email)
            .first()
        )

        password = getpass(
            "Palavra-passe atual dessa conta: "
        )

        if (
            conta is None
            or not conta.check_password(password)
        ):
            raise SystemExit(
                "Credenciais inválidas. "
                "Nenhuma alteração realizada."
            )

        print()
        print(
            "ATENÇÃO: esta operação confere "
            "acesso administrativo à conta verificada."
        )

        confirmacao = input(
            "Escreva PROMOVER para confirmar: "
        ).strip()

        if confirmacao != "PROMOVER":
            print("Operação cancelada.")
            return

        conta.tipo = "Proprietario"
        conta.ativo = True

        db.session.commit()

        print()
        print(
            "Conta verificada e ativada "
            "como Proprietário."
        )


if __name__ == "__main__":
    executar()
