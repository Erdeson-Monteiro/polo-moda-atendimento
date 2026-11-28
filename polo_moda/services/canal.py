"""Canais de envio de mensagens ao cliente.

``CanalMensagem`` é o contrato que a integração oficial com a WhatsApp Business
Platform (Cloud API – RNF10) deverá implementar. No escopo desta disciplina
foram implementados um canal de console (aplicação interativa) e um canal em
memória (testes e demonstração), conforme registrado em docs/alteracoes.md
(ALT-IMP-05).
"""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass

from polo_moda.exceptions import ErroCanalIndisponivel


@dataclass(frozen=True)
class MensagemEnviada:
    numero: str
    conteudo: str
    tipo: str = "texto"  # "texto" ou "imagem"
    legenda: str = ""


class CanalMensagem(ABC):
    """Contrato de envio de mensagens (texto e imagem)."""

    @abstractmethod
    def enviar_texto(self, numero: str, texto: str) -> None:
        """Envia uma mensagem de texto; lança ``ErroCanalIndisponivel`` em falha."""

    @abstractmethod
    def enviar_imagem(self, numero: str, arquivo: str, legenda: str = "") -> None:
        """Envia uma imagem; lança ``ErroCanalIndisponivel`` em falha."""


class CanalMemoria(CanalMensagem):
    """Armazena as mensagens em lista. ``disponivel = False`` simula falha externa."""

    def __init__(self) -> None:
        self.enviadas: list[MensagemEnviada] = []
        self.disponivel = True

    def _registrar(self, mensagem: MensagemEnviada) -> None:
        if not self.disponivel:
            raise ErroCanalIndisponivel("WhatsApp indisponível no momento.")
        self.enviadas.append(mensagem)

    def enviar_texto(self, numero: str, texto: str) -> None:
        self._registrar(MensagemEnviada(numero, texto))

    def enviar_imagem(self, numero: str, arquivo: str, legenda: str = "") -> None:
        self._registrar(MensagemEnviada(numero, arquivo, "imagem", legenda))

    def textos_para(self, numero: str) -> list[str]:
        return [m.conteudo for m in self.enviadas if m.numero == numero and m.tipo == "texto"]

    def limpar(self) -> None:
        self.enviadas.clear()


class CanalConsole(CanalMensagem):
    """Exibe as mensagens no terminal, simulando a conversa no WhatsApp."""

    def __init__(self, saida: Callable[[str], None] | None = None) -> None:
        self._saida = saida or print

    def enviar_texto(self, numero: str, texto: str) -> None:
        self._saida(f"\n  WhatsApp → {numero}:\n  " + texto.replace("\n", "\n  "))

    def enviar_imagem(self, numero: str, arquivo: str, legenda: str = "") -> None:
        self._saida(f"  WhatsApp → {numero}: [imagem {arquivo}] {legenda}")
