from src.rbac import require_tipo

@require_tipo("Proprietario")
def criar_funcionario(dados):
    ...

@require_tipo("Proprietario")
def remover_funcionario(id_funcionario):
    ...

@require_tipo("Proprietario")
def relatorio_financeiro(inicio, fim):
    ...