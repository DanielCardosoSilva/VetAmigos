from functools import wraps

from src import session  # ajustar o import ao teu projeto


def require_tipo(*tipos_permitidos):
    """Só deixa executar a função se o 'tipo' do token JWT estiver em tipos_permitidos."""
    def decorador(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            payload = session.validar_token()   # <- ajustar se o retorno for outro
            tipo = payload.get("tipo") if payload else None
            if tipo not in tipos_permitidos:
                raise PermissionError(
                    f"Acesso negado: '{tipo}' não tem permissão "
                    f"(requer: {', '.join(tipos_permitidos)})"
                )
            return func(*args, **kwargs)
        return wrapper
    return decorador