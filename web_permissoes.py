
"""Permissões web partilhadas com a matriz RBAC da aplicação CLI."""

from functools import wraps

from flask import abort, jsonify, request
from flask_login import current_user, login_required

from src.rbac import PERMISSOES


TIPOS_FUNCIONARIO = (
    "Proprietario",
    "MedicoVeterinario",
    "Rececionista",
)


def pode_aceder(utilizador, modulo):
    """Verifica se uma conta ativa pode aceder ao módulo."""

    if modulo not in PERMISSOES or utilizador is None:
        return False

    return bool(
        getattr(utilizador, "is_authenticated", False)
        and getattr(utilizador, "ativo", False)
        and getattr(utilizador, "tipo", None) in TIPOS_FUNCIONARIO
        and utilizador.tipo in PERMISSOES[modulo]
    )


def exigir_modulo(modulo):
    """Aplica as permissões RBAC a uma rota Flask."""

    if modulo not in PERMISSOES:
        raise ValueError(f"Módulo desconhecido: {modulo}")

    def decorator(funcao):

        @wraps(funcao)
        @login_required
        def wrapper(*args, **kwargs):

            if not pode_aceder(current_user, modulo):

                if request.path.startswith("/api/"):
                    return jsonify({
                        "erro": "Acesso não autorizado."
                    }), 403

                abort(403)

            return funcao(*args, **kwargs)

        return wrapper

    return decorator
