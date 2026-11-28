"""Entidade Registro de recebimento (Figura 10, RF16, RN08)."""

from datetime import datetime

from polo_moda.exceptions import ErroPermissaoNegada, ErroValidacao
from polo_moda.models.enums import TipoRecebimento
from polo_moda.models.usuario import Usuario


class RegistroRecebimento:
    """Forma de recebimento escolhida após a confirmação do pagamento.

    É criado exclusivamente por ``Atendimento.registrar_recebimento`` (composição
    0..1) e é imutável após a criação.
    """

    def __init__(self, tipo, atendente: Usuario, data_hora: datetime | None = None) -> None:
        if not isinstance(atendente, Usuario):
            raise ErroValidacao("O atendente responsável é obrigatório.")
        if not atendente.pode_atender():
            raise ErroPermissaoNegada(f"O perfil {atendente.perfil.rotulo} não pode registrar recebimento.")
        self._tipo = TipoRecebimento.converter(tipo)
        self._atendente = atendente
        self._data_hora = data_hora or datetime.now()

    @property
    def tipo(self) -> TipoRecebimento:
        return self._tipo

    @property
    def atendente(self) -> Usuario:
        return self._atendente

    @property
    def data_hora(self) -> datetime:
        return self._data_hora

    def __str__(self) -> str:
        return f"{self._tipo.rotulo} em {self._data_hora:%d/%m/%Y %H:%M} por {self._atendente.nome}"

    def __repr__(self) -> str:
        return (
            f"RegistroRecebimento(tipo=TipoRecebimento.{self._tipo.name}, "
            f"atendente={self._atendente.login!r})"
        )
