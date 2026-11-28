"""Mensagem trocada em um atendimento (histórico exibido no UC03)."""

from dataclasses import dataclass, field
from datetime import datetime

from polo_moda.exceptions import ErroValidacao


@dataclass(frozen=True)
class Mensagem:
    """Mensagem imutável do histórico da conversa.

    ``autor`` é ``"cliente"``, ``"sistema"`` ou o login do atendente.
    ``automatica`` identifica as respostas automáticas (RF09).
    """

    autor: str
    texto: str
    data_hora: datetime = field(default_factory=datetime.now)
    automatica: bool = False

    def __post_init__(self) -> None:
        if not str(self.autor or "").strip():
            raise ErroValidacao("O autor da mensagem é obrigatório.")
        if not str(self.texto or "").strip():
            raise ErroValidacao("A mensagem não pode ser vazia.")

    def __str__(self) -> str:
        marca = " [automática]" if self.automatica else ""
        return f"{self.data_hora:%d/%m %H:%M} {self.autor}{marca}: {self.texto}"
