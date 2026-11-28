"""Entidade Atendimento (Figura 10) e sua máquina de estados (Figura 9)."""

from collections.abc import Iterable, Mapping
from datetime import datetime
from types import MappingProxyType

from polo_moda.exceptions import (
    ErroAtendimentoJaAssumido,
    ErroPagamentoNaoConfirmado,
    ErroPermissaoNegada,
    ErroTransicaoInvalida,
    ErroValidacao,
)
from polo_moda.models.base import IdentificavelMixin
from polo_moda.models.cliente import Cliente
from polo_moda.models.enums import MotivoEncaminhamento, StatusAtendimento
from polo_moda.models.mensagem import Mensagem
from polo_moda.models.produto import Produto
from polo_moda.models.registro_recebimento import RegistroRecebimento
from polo_moda.models.usuario import Usuario

S = StatusAtendimento


class Atendimento(IdentificavelMixin):
    """Conversa de um cliente com a loja.

    Relacionamentos (Figura 10):
      * Cliente 1 ── 0..* Atendimento (associação)
      * Atendimento 0..* ── 0..* Produto, "consultado em" (associação)
      * Usuario 0..1 ── 0..* Atendimento, "assume" (associação)
      * Atendimento ◆── 0..1 RegistroRecebimento (composição)

    O status só muda pelos métodos de negócio, que respeitam as transições
    da Figura 9 (``TRANSICOES``, um mapeamento imutável).

    Igualdade: dois objetos representam o mesmo atendimento quando têm o mesmo
    ``id``. Como o atendimento é uma entidade mutável cujo ``id`` só existe
    após a persistência, ele não é hashável (``__hash__ = None``).
    """

    TRANSICOES: Mapping[StatusAtendimento, frozenset[StatusAtendimento]] = MappingProxyType(
        {
            S.ATENDIMENTO_AUTOMATICO: frozenset({S.AGUARDANDO_ATENDENTE, S.ENCERRADO}),
            S.AGUARDANDO_ATENDENTE: frozenset({S.EM_ATENDIMENTO_HUMANO}),
            S.EM_ATENDIMENTO_HUMANO: frozenset({S.COMPRA_CONFIRMADA, S.ENCERRADO}),
            S.COMPRA_CONFIRMADA: frozenset({S.ENCERRADO}),
            S.ENCERRADO: frozenset(),
        }
    )

    def __init__(self, cliente: Cliente, *, inicio: datetime | None = None, id: int | None = None) -> None:
        if not isinstance(cliente, Cliente):
            raise ErroValidacao("Todo atendimento deve estar associado a um cliente.")
        self._cliente = cliente
        self._inicio = inicio or datetime.now()
        self._fim: datetime | None = None
        self._status = S.ATENDIMENTO_AUTOMATICO
        self._motivo: MotivoEncaminhamento | None = None
        self._responsavel: Usuario | None = None
        self._registro: RegistroRecebimento | None = None
        self._produtos: list[Produto] = []
        self._mensagens: list[Mensagem] = []
        self._codigo_nao_localizado: str | None = None
        if id is not None:
            self.atribuir_id(id)

    @classmethod
    def restaurar(
        cls,
        *,
        id: int,
        cliente: Cliente,
        inicio: datetime,
        status: StatusAtendimento,
        fim: datetime | None = None,
        motivo: MotivoEncaminhamento | None = None,
        responsavel: Usuario | None = None,
        registro: RegistroRecebimento | None = None,
        produtos: Iterable[Produto] = (),
        mensagens: Iterable[Mensagem] = (),
        codigo_nao_localizado: str | None = None,
    ) -> "Atendimento":
        """Reconstrói um atendimento lido do banco, sem refazer as transições."""
        atendimento = cls(cliente, inicio=inicio, id=id)
        atendimento._status = status
        atendimento._fim = fim
        atendimento._motivo = motivo
        atendimento._responsavel = responsavel
        atendimento._registro = registro
        atendimento._produtos = list(produtos)
        atendimento._mensagens = list(mensagens)
        atendimento._codigo_nao_localizado = codigo_nao_localizado
        return atendimento

    # ------------------------------------------------------------ leitura
    @property
    def cliente(self) -> Cliente:
        return self._cliente

    @property
    def inicio(self) -> datetime:
        return self._inicio

    @property
    def fim(self) -> datetime | None:
        return self._fim

    @property
    def status(self) -> StatusAtendimento:
        return self._status

    @property
    def motivo(self) -> MotivoEncaminhamento | None:
        return self._motivo

    @property
    def responsavel(self) -> Usuario | None:
        return self._responsavel

    @property
    def registro_recebimento(self) -> RegistroRecebimento | None:
        return self._registro

    @property
    def produtos_consultados(self) -> tuple:
        return tuple(self._produtos)

    @property
    def produto_relacionado(self) -> Produto | None:
        """Último produto consultado, exibido na fila (US05)."""
        return self._produtos[-1] if self._produtos else None

    @property
    def mensagens(self) -> tuple:
        return tuple(self._mensagens)

    @property
    def codigo_nao_localizado(self) -> str | None:
        """Último código não localizado (usado para o motivo do encaminhamento)."""
        return self._codigo_nao_localizado

    @property
    def esta_ativo(self) -> bool:
        return self._status is not S.ENCERRADO

    @property
    def em_atendimento_automatico(self) -> bool:
        return self._status is S.ATENDIMENTO_AUTOMATICO

    @property
    def ultima_atividade(self) -> datetime:
        return self._mensagens[-1].data_hora if self._mensagens else self._inicio

    # ------------------------------------------------------- operações
    def registrar_mensagem(
        self, autor: str, texto: str, *, automatica: bool = False, data_hora: datetime | None = None
    ) -> Mensagem:
        if not self.esta_ativo:
            raise ErroTransicaoInvalida("Atendimento encerrado não recebe novas mensagens.")
        mensagem = Mensagem(autor, texto, data_hora or datetime.now(), automatica)
        self._mensagens.append(mensagem)
        return mensagem

    def registrar_consulta(self, produto: Produto) -> None:
        """Associa o produto consultado ao atendimento (RF17)."""
        if not isinstance(produto, Produto):
            raise ErroValidacao("Produto inválido.")
        if produto in self._produtos:
            self._produtos.remove(produto)  # move para o fim: vira o produto relacionado
        self._produtos.append(produto)
        self._codigo_nao_localizado = None

    def registrar_codigo_nao_localizado(self, codigo: str) -> None:
        self._codigo_nao_localizado = str(codigo)

    def encaminhar(self, motivo: MotivoEncaminhamento) -> None:
        """Envia a conversa para a fila humana (RF14)."""
        motivo = MotivoEncaminhamento.converter(motivo)
        self._mudar_status(S.AGUARDANDO_ATENDENTE)
        self._motivo = motivo

    def assumir(self, usuario: Usuario) -> None:
        """Atendente assume a conversa (UC03)."""
        if not isinstance(usuario, Usuario):
            raise ErroValidacao("Usuário inválido.")
        usuario.exigir(usuario.pode_atender(), "assumir conversas")
        if self._responsavel is not None and self.esta_ativo:
            raise ErroAtendimentoJaAssumido(f"Conversa já assumida por {self._responsavel.nome}.")
        self._mudar_status(S.EM_ATENDIMENTO_HUMANO)
        self._responsavel = usuario

    def confirmar_pagamento(self, usuario: Usuario) -> None:
        """Atendente indica que a loja confirmou o pagamento (UC04, passo 1)."""
        usuario.exigir(usuario.pode_atender(), "confirmar pagamentos")
        self._mudar_status(S.COMPRA_CONFIRMADA)

    def registrar_recebimento(
        self, tipo, usuario: Usuario, data_hora: datetime | None = None
    ) -> RegistroRecebimento:
        """Registra retirada ou entrega e encerra o atendimento (RF16, RN08)."""
        if self._status is not S.COMPRA_CONFIRMADA:
            raise ErroPagamentoNaoConfirmado(
                "A forma de recebimento só pode ser registrada após a confirmação do pagamento."
            )
        if not usuario.pode_atender():
            raise ErroPermissaoNegada(f"O perfil {usuario.perfil.rotulo} não pode registrar recebimento.")
        self._registro = RegistroRecebimento(tipo, usuario, data_hora)
        self._mudar_status(S.ENCERRADO)
        self._fim = self._registro.data_hora
        return self._registro

    def encerrar(self, data_hora: datetime | None = None) -> None:
        """Encerra sem compra, por consulta concluída ou inatividade (Figura 9)."""
        if self._status is S.COMPRA_CONFIRMADA:
            raise ErroTransicaoInvalida("Compra confirmada: registre a forma de recebimento para encerrar.")
        self._mudar_status(S.ENCERRADO)
        self._fim = data_hora or datetime.now()

    def _mudar_status(self, novo: StatusAtendimento) -> None:
        if novo not in self.TRANSICOES[self._status]:
            raise ErroTransicaoInvalida(f"Transição inválida: '{self._status.rotulo}' → '{novo.rotulo}'.")
        self._status = novo

    # ------------------------------------------------------- métodos especiais
    def __len__(self) -> int:
        """Quantidade de mensagens no histórico da conversa."""
        return len(self._mensagens)

    def __eq__(self, outro: object) -> bool:
        if not isinstance(outro, Atendimento):
            return NotImplemented
        if self.id is None or outro.id is None:
            return self is outro
        return self.id == outro.id

    __hash__ = None  # type: ignore[assignment]  # entidade mutável: não deve ser chave de dict/set

    def __str__(self) -> str:
        produto = self.produto_relacionado.codigo if self.produto_relacionado else "–"
        motivo = self._motivo.rotulo if self._motivo else "–"
        return (
            f"#{self.id or '?'} {self._cliente} | produto {produto} | motivo: {motivo} | "
            f"{self._status.rotulo}"
        )

    def __repr__(self) -> str:
        return (
            f"Atendimento(id={self.id}, cliente={self._cliente.numero_whatsapp!r}, "
            f"status=StatusAtendimento.{self._status.name})"
        )
