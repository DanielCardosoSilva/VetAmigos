
"""Testes da Sessão 8 do David: controlo de acesso RBAC.

Verifica a autorização de perfis, a validade das sessões JWT
e a proteção dos controladores de funcionários e relatórios.
"""

import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock, patch

import jwt

from src.rbac import (
    PERMISSOES,
    autorizar_modulo,
    require_tipo,
)
from src.seguranca_controllers import ControladorProtegido


@require_tipo("Proprietario")
def acao_restrita(token):
    """Simula uma operação reservada ao Proprietário."""
    return "ok"


@contextmanager
def simular_sessao(tipo="Proprietario", ativo=True,
                  tipo_token=None):
    """Simula um JWT válido e um funcionário na base de dados."""

    if tipo_token is None:
        tipo_token = tipo

    payload = {
        "sub": "utilizador_teste",
        "tipo": tipo_token,
    }

    funcionario = SimpleNamespace(
        nome_utilizador="utilizador_teste",
        tipo=tipo,
        ativo=ativo,
    )

    with patch(
        "src.rbac.validar_token",
        return_value=payload,
    ), patch(
        "src.rbac.FuncionarioRepository",
    ) as repo:

        repo.return_value.obter_por_nome_utilizador.return_value = (
            funcionario
        )

        yield repo


class TestDecoradorRBAC(unittest.TestCase):
    """Testes do decorador @require_tipo."""

    def test_proprietario_autorizado(self):
        with simular_sessao("Proprietario"):
            resultado = acao_restrita("token_valido")

        self.assertEqual(resultado, "ok")

    def test_recepcionista_bloqueado(self):
        with simular_sessao("Rececionista"):
            with self.assertRaises(PermissionError):
                acao_restrita("token_valido")

    def test_veterinario_bloqueado(self):
        with simular_sessao("MedicoVeterinario"):
            with self.assertRaises(PermissionError):
                acao_restrita("token_valido")

    def test_sem_token_bloqueado(self):
        with self.assertRaises(PermissionError):
            acao_restrita(None)

    def test_funcionario_desativado_bloqueado(self):
        with simular_sessao(
            tipo="Proprietario",
            ativo=False,
        ):
            with self.assertRaises(PermissionError):
                acao_restrita("token_valido")

    def test_perfil_token_diferente_da_base_dados(self):
        with simular_sessao(
            tipo="Rececionista",
            tipo_token="Proprietario",
        ):
            with self.assertRaises(PermissionError):
                acao_restrita("token_valido")

    def test_token_expirado_bloqueado(self):
        with patch(
            "src.rbac.validar_token",
            side_effect=jwt.ExpiredSignatureError(
                "Token expirado"
            ),
        ):
            with self.assertRaises(PermissionError):
                acao_restrita("token_expirado")

    def test_token_invalido_bloqueado(self):
        with patch(
            "src.rbac.validar_token",
            side_effect=jwt.InvalidTokenError(
                "Token inválido"
            ),
        ):
            with self.assertRaises(PermissionError):
                acao_restrita("token_invalido")

    def test_decorador_sem_perfis_e_rejeitado(self):
        with self.assertRaises(ValueError):
            require_tipo()

    def test_decorador_preserva_nome_da_funcao(self):
        self.assertEqual(
            acao_restrita.__name__,
            "acao_restrita",
        )


class TestPermissoesModulos(unittest.TestCase):
    """Testes das permissões de funcionários e relatórios."""

    def test_funcionarios_reservado_ao_proprietario(self):
        self.assertEqual(
            PERMISSOES["funcionario"],
            ("Proprietario",),
        )

    def test_relatorios_reservados_ao_proprietario(self):
        self.assertEqual(
            PERMISSOES["relatorio"],
            ("Proprietario",),
        )

    def test_proprietario_pode_gerir_funcionarios(self):
        with simular_sessao("Proprietario"):
            dados = autorizar_modulo(
                "token_valido",
                "funcionario",
            )

        self.assertEqual(dados["tipo"], "Proprietario")

    def test_proprietario_pode_consultar_relatorios(self):
        with simular_sessao("Proprietario"):
            dados = autorizar_modulo(
                "token_valido",
                "relatorio",
            )

        self.assertEqual(dados["tipo"], "Proprietario")

    def test_recepcionista_nao_gera_relatorios(self):
        with simular_sessao("Rececionista"):
            with self.assertRaises(PermissionError):
                autorizar_modulo(
                    "token_valido",
                    "relatorio",
                )

    def test_veterinario_nao_gera_funcionarios(self):
        with simular_sessao("MedicoVeterinario"):
            with self.assertRaises(PermissionError):
                autorizar_modulo(
                    "token_valido",
                    "funcionario",
                )

    def test_modulo_inexistente_rejeitado(self):
        with self.assertRaises(PermissionError):
            autorizar_modulo(
                "token_valido",
                "modulo_inexistente",
            )


class TestControllersProtegidos(unittest.TestCase):
    """Testes de autorização antes da execução de operações."""

    def test_proprietario_pode_registar_funcionario(self):
        controller = Mock()
        controller.registar.return_value = "registado"

        protegido = ControladorProtegido(
            controller,
            "funcionario",
            "token_valido",
        )

        with simular_sessao("Proprietario"):
            resultado = protegido.registar(
                "dados_teste"
            )

        self.assertEqual(resultado, "registado")
        controller.registar.assert_called_once_with(
            "dados_teste"
        )

    def test_recepcionista_nao_regista_funcionario(self):
        controller = Mock()

        protegido = ControladorProtegido(
            controller,
            "funcionario",
            "token_valido",
        )

        with simular_sessao("Rececionista"):
            with self.assertRaises(PermissionError):
                protegido.registar("dados_teste")

        controller.registar.assert_not_called()

    def test_proprietario_pode_consultar_relatorio(self):
        controller = Mock()
        controller.mensal.return_value = {
            "consultas": 10,
            "faturado": 500.0,
        }

        protegido = ControladorProtegido(
            controller,
            "relatorio",
            "token_valido",
        )

        with simular_sessao("Proprietario"):
            resultado = protegido.mensal("2026-12")

        self.assertEqual(
            resultado["faturado"],
            500.0,
        )
        controller.mensal.assert_called_once_with(
            "2026-12"
        )

    def test_recepcionista_nao_consulta_relatorio(self):
        controller = Mock()

        protegido = ControladorProtegido(
            controller,
            "relatorio",
            "token_valido",
        )

        with simular_sessao("Rececionista"):
            with self.assertRaises(PermissionError):
                protegido.mensal("2026-12")

        controller.mensal.assert_not_called()

    def test_token_revalidado_em_cada_operacao(self):
        controller = Mock()
        controller.listar.return_value = []

        protegido = ControladorProtegido(
            controller,
            "funcionario",
            "token_valido",
        )

        with simular_sessao("Proprietario"):
            protegido.listar()

        with simular_sessao("Rececionista"):
            with self.assertRaises(PermissionError):
                protegido.listar()

        controller.listar.assert_called_once()


if __name__ == "__main__":
    unittest.main()
