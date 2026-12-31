# Falha esperada: entrada inválida ou serviço externo fora do ar.
# Ao contrário de uma exceção interna, essa mensagem é segura de mostrar pro modelo.
class ToolError(Exception):
    pass
