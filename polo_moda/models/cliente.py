"""Entidade Cliente (Figura 10): número do WhatsApp e nome opcional."""

import re

from polo_moda.exceptions import ErroValidacao
from polo_moda.models.base import IdentificavelMixin, Pessoa


class Cliente(Pessoa, IdentificavelMixin):
    """Cliente que interage pelo WhatsApp, sem login (Quadro 8).

    O número é a identidade do cliente e não pode ser alterado após a criação.
    Para minimizar a exposição de dados pessoais (RN09, RNF04), relatórios
    utilizam ``numero_mascarado``.
    """

    nome_obrigatorio = False
    _MIN_DIGITOS = 10
    _MAX_DIGITOS = 13

    def __init__(self, numero_whatsapp: str, nome: str | None = None, *, id: int | None = None) -> None:
        super().__init__(nome)
        self._numero_whatsapp = self.normalizar_numero(numero_whatsapp)
        if id is not None:
            self.atribuir_id(id)

    @classmethod
    def normalizar_numero(cls, numero: str) -> str:
        """Remove caracteres de formatação e valida a quantidade de dígitos."""
        digitos = re.sub(r"\D", "", str(numero or ""))
        if not cls._MIN_DIGITOS <= len(digitos) <= cls._MAX_DIGITOS:
            raise ErroValidacao(
                f"Número de WhatsApp inválido: deve conter de {cls._MIN_DIGITOS} "
                f"a {cls._MAX_DIGITOS} dígitos."
            )
        return digitos

    @property
    def numero_whatsapp(self) -> str:
        return self._numero_whatsapp

    @property
    def numero_mascarado(self) -> str:
        """Exibe apenas os quatro últimos dígitos (RN09)."""
        return "*" * (len(self._numero_whatsapp) - 4) + self._numero_whatsapp[-4:]

    def identificacao(self) -> str:
        return self.nome or self.numero_mascarado

    def __eq__(self, outro: object) -> bool:
        if not isinstance(outro, Cliente):
            return NotImplemented
        return self._numero_whatsapp == outro._numero_whatsapp

    def __hash__(self) -> int:
        return hash(self._numero_whatsapp)

    def __repr__(self) -> str:
        return f"Cliente(numero_whatsapp={self._numero_whatsapp!r}, nome={self.nome!r})"
