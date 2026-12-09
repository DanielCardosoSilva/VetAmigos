
"""Testes de controlo de acesso RBAC do VetAmigos."""

from unittest.mock import patch, Mock

import pytest

from src.rbac import require_tipo


@require_tipo("Proprietario")
def acao_restrita(token):
    """Operação de teste reservada ao Proprietário."""
    return "ok"


def criar_funcionario_falso(tipo):
    """Simula um funcionário ativo com um perfil."""
    return Mock(
        ativo=True,
        tipo=tipo,
    )


def test_proprietario_acede_com_sucesso():
    """O Proprietário autenticado pode executar a operação."""

    payload = {
        "sub": "proprietario_teste",
        "tipo": "Proprietario",
    }

    funcionario = criar_funcionario_falso(
        "Proprietario"
    )

    with (
        patch(
            "src.rbac.validar_token",
            return_value=payload,
        ),
        patch(
            "src.rbac.FuncionarioRepository"
        ) as repositorio,
    ):

        repositorio.return_value.obter_por_nome_utilizador.return_value = (
            funcionario
        )

        assert acao_restrita("token_valido") == "ok"


def test_recepcionista_bloqueado():
    """A Rececionista não pode executar operações de Proprietário."""

    payload = {
        "sub": "rececionista_teste",
        "tipo": "Rececionista",
    }

    funcionario = criar_funcionario_falso(
        "Rececionista"
    )

    with (
        patch(
            "src.rbac.validar_token",
            return_value=payload,
        ),
        patch(
            "src.rbac.FuncionarioRepository"
        ) as repositorio,
    ):

        repositorio.return_value.obter_por_nome_utilizador.return_value = (
            funcionario
        )

        with pytest.raises(PermissionError):
            acao_restrita("token_valido")


def test_sem_token_bloqueado():
    """Uma operação protegida rejeita sessões inexistentes."""

    with pytest.raises(PermissionError):
        acao_restrita(None)


def test_funcionario_desativado_bloqueado():
    """Um funcionário desativado não pode utilizar o token."""

    payload = {
        "sub": "proprietario_teste",
        "tipo": "Proprietario",
    }

    funcionario = Mock(
        ativo=False,
        tipo="Proprietario",
    )

    with (
        patch(
            "src.rbac.validar_token",
            return_value=payload,
        ),
        patch(
            "src.rbac.FuncionarioRepository"
        ) as repositorio,
    ):

        repositorio.return_value.obter_por_nome_utilizador.return_value = (
            funcionario
        )

        with pytest.raises(PermissionError):
            acao_restrita("token_valido")


def test_tipo_token_diferente_do_funcionario():
    """Rejeita tokens cujo perfil não corresponde ao da BD."""

    payload = {
        "sub": "funcionario_teste",
        "tipo": "Proprietario",
    }

    funcionario = criar_funcionario_falso(
        "Rececionista"
    )

    with (
        patch(
            "src.rbac.validar_token",
            return_value=payload,
        ),
        patch(
            "src.rbac.FuncionarioRepository"
        ) as repositorio,
    ):

        repositorio.return_value.obter_por_nome_utilizador.return_value = (
            funcionario
        )

        with pytest.raises(PermissionError):
            acao_restrita("token_valido")
