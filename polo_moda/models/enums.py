"""Enumerações do domínio (valores fechados definidos nos requisitos)."""

from enum import Enum

from polo_moda.exceptions import ErroValidacao


class _EnumComRotulo(Enum):
    """Enum cujo ``value`` é o rótulo exibido ao usuário."""

    @property
    def rotulo(self) -> str:
        return self.value

    @classmethod
    def converter(cls, valor):
        """Aceita o próprio membro, o nome (``"DISPONIVEL"``) ou o rótulo."""
        if isinstance(valor, cls):
            return valor
        if isinstance(valor, str):
            texto = valor.strip()
            for membro in cls:
                if texto.upper() == membro.name or texto.lower() == membro.value.lower():
                    return membro
        opcoes = ", ".join(m.value for m in cls)
        raise ErroValidacao(f"Valor inválido para {cls.__name__}: {valor!r}. Opções: {opcoes}.")


class Disponibilidade(_EnumComRotulo):
    """Situação comercial de um produto ou variação (Quadro 10, RF06)."""

    DISPONIVEL = "Disponível"
    BAIXO_ESTOQUE = "Baixo estoque"
    INDISPONIVEL = "Indisponível"


class StatusAtendimento(_EnumComRotulo):
    """Estados do atendimento (Figura 9 e Quadro 28)."""

    ATENDIMENTO_AUTOMATICO = "Atendimento automático"
    AGUARDANDO_ATENDENTE = "Aguardando atendente"
    EM_ATENDIMENTO_HUMANO = "Em atendimento humano"
    COMPRA_CONFIRMADA = "Compra confirmada"
    ENCERRADO = "Encerrado"


class MotivoEncaminhamento(_EnumComRotulo):
    """Motivos de encaminhamento para a fila humana (UC02, RN05, RN13)."""

    SOLICITACAO_CLIENTE = "solicitação do cliente"
    COMPRA_PAGAMENTO = "compra ou pagamento"
    CODIGO_NAO_LOCALIZADO = "código não localizado"
    DUVIDA_NAO_ATENDIDA = "dúvida não atendida"
    FALHA_INTEGRACAO = "falha de integração"
    REGISTRO_MANUAL = "registro manual"


class TipoRecebimento(_EnumComRotulo):
    """Forma de recebimento da compra (RF16, RN08)."""

    RETIRADA_LOJA = "Retirada na loja"
    ENTREGA_LOJA = "Entrega pela loja"


class Perfil(_EnumComRotulo):
    """Perfis de acesso dos usuários internos (RF18, Quadro 15)."""

    ADMINISTRADOR = "Administrador"
    ATENDENTE = "Atendente"
    GESTOR = "Gestor"


class Necessidade(Enum):
    """Necessidade identificada na mensagem do cliente (RF10)."""

    CONSULTAR_PRODUTO = "consultar produto"
    FALAR_ATENDENTE = "falar com atendente"
    COMPRAR = "comprar"
    ENCERRAR = "encerrar"
    DESCONHECIDA = "desconhecida"
