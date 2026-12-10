
"""Testes da Sessão 8: bcrypt, JWT e MFA."""

import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

import jwt

from src.controllers.auth_controller import AuthController
from src.services.session import (
    criar_token,
    terminar_sessao,
    validar_token,
)


CHAVE_TESTES = "chave-de-testes-vetamigos-2026-com-mais-de-32-bytes"


class TestSessao8JWT(unittest.TestCase):

    def setUp(self):
        self.ambiente = patch.dict(
            "os.environ",
            {
                "VETAMIGOS_SECRET": CHAVE_TESTES,
                "VETAMIGOS_EXPIRY_HOURS": "8",
            },
        )
        self.ambiente.start()

        self.funcionario = SimpleNamespace(
            nome_utilizador="veterinario_teste",
            nome="Veterinário de Teste",
            tipo="MedicoVeterinario",
            ativo=True,
        )

    def tearDown(self):
        self.ambiente.stop()

    def test_criar_e_validar_token(self):
        token = criar_token(self.funcionario)
        dados = validar_token(token)

        self.assertEqual(
            dados["sub"],
            "veterinario_teste",
        )
        self.assertEqual(
            dados["tipo"],
            "MedicoVeterinario",
        )

    def test_token_tem_duracao_de_oito_horas(self):
        token = criar_token(self.funcionario)
        dados = validar_token(token)

        self.assertEqual(
            dados["exp"] - dados["iat"],
            8 * 60 * 60,
        )

    def test_token_adulterado_e_rejeitado(self):
        token = criar_token(self.funcionario)

        partes = token.split(".")
        assinatura = partes[2]

        primeiro = (
            "A" if assinatura[0] != "A" else "B"
        )

        partes[2] = primeiro + assinatura[1:]
        adulterado = ".".join(partes)

        with self.assertRaises(jwt.InvalidTokenError):
            validar_token(adulterado)

    def test_token_expirado_e_rejeitado(self):
        token = criar_token(self.funcionario)
        dados = validar_token(token)

        dados["iat"] = 1000000000
        dados["nbf"] = 1000000000
        dados["exp"] = 1000000001

        expirado = jwt.encode(
            dados,
            CHAVE_TESTES,
            algorithm="HS256",
        )

        with self.assertRaises(jwt.ExpiredSignatureError):
            validar_token(expirado)

    def test_token_revogado_e_rejeitado(self):
        token = criar_token(self.funcionario)

        self.assertTrue(terminar_sessao(token))

        with self.assertRaises(jwt.InvalidTokenError):
            validar_token(token)

    def test_proprietario_precisa_de_mfa(self):
        proprietario = SimpleNamespace(
            nome_utilizador="proprietario_teste",
            nome="Proprietário de Teste",
            tipo="Proprietario",
            ativo=True,
        )

        with self.assertRaises(PermissionError):
            criar_token(proprietario)

    def test_conta_inativa_nao_recebe_token(self):
        self.funcionario.ativo = False

        with self.assertRaises(PermissionError):
            criar_token(self.funcionario)

    @patch(
        "src.controllers.auth_controller."
        "mfa_service.verificar_codigo",
        return_value=True,
    )
    @patch(
        "src.controllers.auth_controller."
        "mfa_service.mfa_ativo",
        return_value=True,
    )
    def test_login_proprietario_com_mfa(
        self,
        mock_mfa_ativo,
        mock_verificar_codigo,
    ):
        proprietario = SimpleNamespace(
            nome_utilizador="proprietario_teste",
            nome="Proprietário de Teste",
            tipo="Proprietario",
            ativo=True,
        )

        servico = Mock()
        servico.iniciar_sessao.return_value = proprietario

        controlador = AuthController(servico)

        token = controlador.iniciar_sessao_token(
            "proprietario_teste",
            "senha_teste",
            "123456",
        )

        dados = validar_token(token)

        self.assertEqual(dados["tipo"], "Proprietario")
        self.assertTrue(dados["mfa"])
        mock_mfa_ativo.assert_called_once()
        mock_verificar_codigo.assert_called_once()

    @patch(
        "src.controllers.auth_controller."
        "mfa_service.mfa_ativo",
        return_value=False,
    )
    def test_login_proprietario_sem_mfa_bloqueado(
        self,
        mock_mfa_ativo,
    ):
        proprietario = SimpleNamespace(
            nome_utilizador="proprietario_teste",
            nome="Proprietário de Teste",
            tipo="Proprietario",
            ativo=True,
        )

        servico = Mock()
        servico.iniciar_sessao.return_value = proprietario

        controlador = AuthController(servico)

        with self.assertRaises(PermissionError):
            controlador.iniciar_sessao_token(
                "proprietario_teste",
                "senha_teste",
            )


if __name__ == "__main__":
    unittest.main()
