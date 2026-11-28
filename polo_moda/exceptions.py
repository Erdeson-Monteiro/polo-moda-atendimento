"""Exceções de domínio do sistema.

Cada exceção representa uma situação inválida prevista nas regras de negócio,
permitindo que a interface trate o erro com uma mensagem adequada.
"""


class ErroSistema(Exception):
    """Classe base de todas as exceções do sistema."""


class ErroValidacao(ErroSistema, ValueError):
    """Dado inválido informado na criação ou alteração de um objeto."""


class ErroCodigoDuplicado(ErroValidacao):
    """Código de produto já utilizado (RN01, RF07)."""


class ErroProdutoNaoEncontrado(ErroSistema, LookupError):
    """Código informado não corresponde a um produto publicado (RN02, RN05)."""


class ErroProdutoReferenciado(ErroSistema):
    """Produto não pode ser excluído porque é referenciado por atendimentos (RF07)."""


class ErroPermissaoNegada(ErroSistema, PermissionError):
    """Usuário sem permissão para a operação solicitada (RN07, RF18)."""


class ErroCredenciaisInvalidas(ErroSistema):
    """Login ou senha inválidos (UC08). A mensagem não revela qual dado está errado."""


class ErroSessaoExpirada(ErroSistema):
    """Sessão encerrada por inatividade ou logout (RNF03)."""


class ErroTransicaoInvalida(ErroSistema):
    """Mudança de estado do atendimento não prevista na Figura 9."""


class ErroAtendimentoJaAssumido(ErroTransicaoInvalida):
    """Conversa já assumida por outro atendente (UC03 – A1)."""


class ErroPagamentoNaoConfirmado(ErroTransicaoInvalida):
    """Tentativa de registrar recebimento sem pagamento confirmado (RN08)."""


class ErroRegistroNaoEncontrado(ErroSistema, LookupError):
    """Registro (usuário, atendimento etc.) inexistente."""


class ErroCanalIndisponivel(ErroSistema):
    """Falha no canal de mensagens (WhatsApp) – aciona a contingência manual (RN10)."""
