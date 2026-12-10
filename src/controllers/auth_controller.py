
"""Controlador de autenticação, MFA e emissão de JWT."""

from src.services import mfa_service
from src.services.session import criar_token


class AuthController:
    """Coordena autenticação e verificação multifator."""

    def __init__(self, funcionario_service):
        """Inicializa o controlador com o serviço de funcionários."""
        self.service = funcionario_service

    def iniciar_sessao(self, utilizador, palavra_passe):
        """Mantém compatibilidade com os clientes existentes.

        Este método continua a devolver o funcionário,
        até os consumidores antigos serem adaptados
        para utilizar iniciar_sessao_token().
        """

        return self.service.iniciar_sessao(
            utilizador,
            palavra_passe,
        )

    def iniciar_sessao_token(
        self,
        utilizador,
        palavra_passe,
        codigo_mfa=None,
    ):
        """Autentica e devolve um JWT.

        Proprietários necessitam de MFA ativo e de um
        código TOTP válido antes da emissão do token.
        """

        funcionario = self.service.iniciar_sessao(
            utilizador,
            palavra_passe,
        )

        if funcionario.tipo == "Proprietario":
            if not mfa_service.mfa_ativo(utilizador):
                raise PermissionError(
                    "Configure o MFA antes de iniciar "
                    "uma sessão com token."
                )

            if not codigo_mfa:
                raise PermissionError(
                    "Introduza o código MFA."
                )

            if not mfa_service.verificar_codigo(
                utilizador,
                codigo_mfa,
            ):
                raise ValueError(
                    "Código MFA inválido."
                )

            return criar_token(
                funcionario,
                mfa_confirmado=True,
            )

        return criar_token(
            funcionario,
            mfa_confirmado=False,
        )

    def registar(self, *args, **kwargs):
        """Impede registos sem autorização."""

        raise PermissionError(
            "Utilize o FuncionarioController "
            "para registar funcionários."
        )

    def configurar_mfa(self, nome_utilizador):
        """Inicia a configuração TOTP do proprietário."""

        return mfa_service.iniciar_configuracao(
            nome_utilizador
        )

    def verificar_mfa(self, nome_utilizador, codigo):
        """Valida um código ou confirma a configuração."""

        if mfa_service.mfa_ativo(nome_utilizador):
            return mfa_service.verificar_codigo(
                nome_utilizador,
                codigo,
            )

        return mfa_service.confirmar_configuracao(
            nome_utilizador,
            codigo,
        )
