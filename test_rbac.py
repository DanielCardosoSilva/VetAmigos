import pytest
from unittest.mock import patch

from src.rbac import require_tipo


@require_tipo("Proprietario")
def acao_restrita():
    return "ok"


def test_proprietario_acede_com_sucesso():
    with patch("src.rbac.session.validar_token", return_value={"tipo": "Proprietario"}):
        assert acao_restrita() == "ok"


def test_recepcionista_bloqueado():
    with patch("src.rbac.session.validar_token", return_value={"tipo": "Recepcionista"}):
        with pytest.raises(PermissionError):
            acao_restrita()