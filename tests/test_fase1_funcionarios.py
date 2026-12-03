
"""Testes de integração da Fase 1 do VetAmigos."""

import os
import sys
import tempfile

from pathlib import Path


RAIZ = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(RAIZ))


def executar():

    with tempfile.TemporaryDirectory() as pasta:

        caminho_bd = Path(pasta) / "fase1.db"

        os.environ["VETAMIGOS_WEB_DATABASE"] = (
            "sqlite:///" + caminho_bd.as_posix()
        )

        os.environ["VETAMIGOS_FLASK_SECRET"] = (
            "chave-de-testes-fase1-com-pelo-menos-32-bytes"
        )

        from app import app
        from extensions import db
        from models import Utilizador

        try:

            with app.test_client() as client:

                def preparar_csrf():

                    with client.session_transaction() as sess:
                        sess["_csrf_token"] = "token-fase1"

                    return {
                        "_csrf_token": "token-fase1"
                    }

                # Confirmar que não existem contas.
                with app.app_context():
                    assert (
                        db.session.query(Utilizador).count()
                        == 0
                    )

                # Primeiro registo disponível.
                resposta = client.get("/registo")

                assert resposta.status_code == 200

                dados = preparar_csrf()

                dados.update(
                    nome="Proprietario Teste",
                    email="dono@example.test",
                    password="PasswordTeste123!",
                    confirmar="PasswordTeste123!",
                )

                resposta = client.post(
                    "/registo",
                    data=dados,
                )

                assert resposta.status_code == 302, (
                    resposta.status_code,
                    resposta.get_data(as_text=True)[:300],
                )

                with app.app_context():

                    dono = (
                        db.session.query(Utilizador)
                        .filter_by(email="dono@example.test")
                        .one()
                    )

                    assert dono.tipo == "Proprietario"
                    assert dono.ativo is True

                print(
                    "OK - Primeira conta criada como Proprietário"
                )

                # O registo público deve fechar.
                resposta = client.get("/registo")

                assert resposta.status_code == 403

                print(
                    "OK - Registo público encerrado"
                )

                # Proprietário deve conseguir gerir funcionários.
                resposta = client.get("/funcionarios")

                assert resposta.status_code == 200

                dados = preparar_csrf()

                dados.update(
                    nome="Veterinario Teste",
                    email="vet@example.test",
                    password="PasswordTeste456!",
                    confirmar="PasswordTeste456!",
                    tipo="MedicoVeterinario",
                )

                resposta = client.post(
                    "/funcionarios/novo",
                    data=dados,
                )

                assert resposta.status_code == 302

                with app.app_context():

                    vet = (
                        db.session.query(Utilizador)
                        .filter_by(email="vet@example.test")
                        .one()
                    )

                    assert vet.tipo == "MedicoVeterinario"
                    assert vet.ativo is True

                    vet_id = vet.id

                print(
                    "OK - Proprietário criou um funcionário"
                )

                # Simular sessão do veterinário.
                with client.session_transaction() as sess:

                    sess["_user_id"] = str(vet_id)
                    sess["_fresh"] = True

                # Veterinário não gere funcionários.
                resposta = client.get("/funcionarios")

                assert resposta.status_code == 403

                # A matriz original não dá acesso
                # ao módulo animal ao veterinário.
                resposta = client.get("/animais")

                assert resposta.status_code == 403

                resposta = client.get("/api/animais")

                assert resposta.status_code == 403

                # O veterinário pode aceder às consultas.
                resposta = client.get("/consultas/novo")

                assert resposta.status_code == 200

                print(
                    "OK - Veterinário sujeito ao RBAC"
                )

                # Desativar a conta e confirmar bloqueio.
                with app.app_context():

                    vet = db.session.get(
                        Utilizador,
                        vet_id,
                    )

                    vet.ativo = False
                    db.session.commit()

                resposta = client.get("/consultas/novo")

                assert resposta.status_code == 302

                print(
                    "OK - Conta desativada perde acesso"
                )

        finally:
            # Libertar a base de dados temporária no Windows.
            with app.app_context():
                db.session.remove()
                db.engine.dispose()

    print()
    print("TODOS OS TESTES DA FASE 1 PASSARAM")


if __name__ == "__main__":
    executar()
