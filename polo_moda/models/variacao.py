"""Entidade Variação (Figura 10): tamanho, cor e disponibilidade."""

from polo_moda.exceptions import ErroValidacao
from polo_moda.models.enums import Disponibilidade


class Variacao:
    """Combinação de tamanho e cor comercializada de um produto (glossário).

    Componente do produto (composição): só existe dentro de um ``Produto``.
    Tamanho e cor formam a identidade da variação e são somente leitura, o que
    mantém ``__hash__`` estável; apenas a disponibilidade pode mudar (RF06).
    """

    TAMANHO_MAX = 10
    COR_MAX = 30

    def __init__(self, tamanho: str, cor: str, disponibilidade=Disponibilidade.DISPONIVEL) -> None:
        self._tamanho = self._validar_tamanho(tamanho)
        self._cor = self._validar_cor(cor)
        self.disponibilidade = disponibilidade

    @classmethod
    def _validar_tamanho(cls, valor: str) -> str:
        texto = str(valor or "").strip().upper()
        if not 1 <= len(texto) <= cls.TAMANHO_MAX:
            raise ErroValidacao(f"Tamanho inválido: informe de 1 a {cls.TAMANHO_MAX} caracteres.")
        return texto

    @classmethod
    def _validar_cor(cls, valor: str) -> str:
        texto = " ".join(str(valor or "").split())
        if not 1 <= len(texto) <= cls.COR_MAX:
            raise ErroValidacao(f"Cor inválida: informe de 1 a {cls.COR_MAX} caracteres.")
        return texto[0].upper() + texto[1:]

    @property
    def tamanho(self) -> str:
        return self._tamanho

    @property
    def cor(self) -> str:
        return self._cor

    @property
    def disponibilidade(self) -> Disponibilidade:
        return self._disponibilidade

    @disponibilidade.setter
    def disponibilidade(self, valor: Disponibilidade | str) -> None:
        self._disponibilidade = Disponibilidade.converter(valor)

    @property
    def chave(self) -> tuple[str, str]:
        """Identidade da variação: tamanho e cor, sem diferenciar maiúsculas."""
        return (self._tamanho, self._cor.lower())

    def __eq__(self, outra: object) -> bool:
        if not isinstance(outra, Variacao):
            return NotImplemented
        return self.chave == outra.chave

    def __hash__(self) -> int:
        return hash(self.chave)

    def __str__(self) -> str:
        return f"{self._tamanho} / {self._cor} – {self._disponibilidade.rotulo}"

    def __repr__(self) -> str:
        return (
            f"Variacao(tamanho={self._tamanho!r}, cor={self._cor!r}, "
            f"disponibilidade=Disponibilidade.{self._disponibilidade.name})"
        )
