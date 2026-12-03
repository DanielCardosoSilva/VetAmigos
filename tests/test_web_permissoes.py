
"""Testes das permissões web do VetAmigos."""

import unittest
from types import SimpleNamespace

from web_permissoes import (
    PERMISSOES,
    TIPOS_FUNCIONARIO,
    pode_aceder,
)


def funcionario(tipo, ativo=True, autenticado=True):
    """Cria um funcionário fictício para os testes."""
    return SimpleNamespace(
        tipo=tipo,
        ativo=ativo,
        is_authenticated=autenticado,
    )


class TestPermissoesWeb(unittest.TestCase):

    def test_tipos_funcionario(self):
        self.assertEqual(
            set(TIPOS_FUNCIONARIO),
            {
                "Proprietario",
                "MedicoVeterinario",
                "Rececionista",
            },
        )

    def test_proprietario_tem_acesso_a_todos_modulos(self):
        utilizador = funcionario("Proprietario")

        for modulo in PERMISSOES:
            with self.subTest(modulo=modulo):
                self.assertTrue(
                    pode_aceder(utilizador, modulo)
                )

    def test_veterinario_tem_acesso_clinico(self):
        utilizador = funcionario("MedicoVeterinario")

        for modulo in (
            "consulta",
            "vacina",
            "medicamento",
            "receita",
        ):
            with self.subTest(modulo=modulo):
                self.assertTrue(
                    pode_aceder(utilizador, modulo)
                )

    def test_veterinario_nao_gerencia_funcionarios(self):
        utilizador = funcionario("MedicoVeterinario")

        self.assertFalse(
            pode_aceder(utilizador, "funcionario")
        )

    def test_recepcionista_tem_acesso_administrativo(self):
        utilizador = funcionario("Rececionista")

        for modulo in (
            "cliente",
            "animal",
            "consulta",
            "fatura",
        ):
            with self.subTest(modulo=modulo):
                self.assertTrue(
                    pode_aceder(utilizador, modulo)
                )

    def test_recepcionista_nao_emite_receitas(self):
        utilizador = funcionario("Rececionista")

        self.assertFalse(
            pode_aceder(utilizador, "receita")
        )

    def test_conta_desativada_nao_tem_acesso(self):
        utilizador = funcionario(
            "Proprietario",
            ativo=False,
        )

        for modulo in PERMISSOES:
            with self.subTest(modulo=modulo):
                self.assertFalse(
                    pode_aceder(utilizador, modulo)
                )

    def test_conta_nao_autenticada(self):
        utilizador = funcionario(
            "Proprietario",
            autenticado=False,
        )

        self.assertFalse(
            pode_aceder(utilizador, "funcionario")
        )

    def test_conta_sem_perfil(self):
        utilizador = funcionario(None)

        self.assertFalse(
            pode_aceder(utilizador, "animal")
        )

    def test_modulo_inexistente(self):
        utilizador = funcionario("Proprietario")

        self.assertFalse(
            pode_aceder(utilizador, "modulo_inexistente")
        )


if __name__ == "__main__":
    unittest.main()
