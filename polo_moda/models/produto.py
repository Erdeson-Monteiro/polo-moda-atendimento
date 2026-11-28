"""Entidade Produto (Figura 10, Quadro 10, RF01–RF07)."""

import re
from decimal import Decimal, InvalidOperation

from polo_moda.exceptions import ErroValidacao
from polo_moda.models.base import IdentificavelMixin
from polo_moda.models.enums import Disponibilidade
from polo_moda.models.imagem import Imagem
from polo_moda.models.variacao import Variacao


class Produto(IdentificavelMixin):
    """Peça do catálogo identificada por código único.

    Relacionamentos:
      * Produto ◆── 0..* Variacao (composição)
      * Produto ◆── 1..* Imagem   (composição; ao menos uma para publicar – RF03)

    O produto controla o ciclo de vida das variações e imagens: elas são
    criadas pelos métodos ``adicionar_*`` e expostas somente como tuplas, para
    que não sejam incluídas ou removidas sem passar pelas validações.
    """

    NOME_MAX = 100
    DESCRICAO_MAX = 500
    _PADRAO_CODIGO = re.compile(r"^[A-Z0-9][A-Z0-9-]{0,19}$")

    def __init__(
        self,
        codigo: str,
        nome: str,
        preco,
        descricao: str = "",
        disponibilidade=Disponibilidade.DISPONIVEL,
        *,
        publicado: bool = False,
        id: int | None = None,
    ) -> None:
        self._codigo = self.normalizar_codigo(codigo)
        self.nome = nome
        self.preco = preco
        self.descricao = descricao
        self.disponibilidade = disponibilidade
        self._variacoes: list[Variacao] = []
        self._imagens: list[Imagem] = []
        self._publicado = bool(publicado)
        if id is not None:
            self.atribuir_id(id)

    # --------------------------------------------------------------- código
    @classmethod
    def normalizar_codigo(cls, codigo) -> str:
        """Valida o formato do código (RN02): letras, números e hífen, até 20 caracteres."""
        texto = str(codigo if codigo is not None else "").strip().upper()
        if not cls._PADRAO_CODIGO.match(texto):
            raise ErroValidacao(f"Código de produto inválido: {codigo!r}.")
        return texto

    @property
    def codigo(self) -> str:
        """Somente leitura: o código não muda enquanto houver referência (RF07)."""
        return self._codigo

    # --------------------------------------------------------- dados básicos
    @property
    def nome(self) -> str:
        return self._nome

    @nome.setter
    def nome(self, valor: str) -> None:
        texto = " ".join(str(valor or "").split())
        if not texto:
            raise ErroValidacao("O nome do produto é obrigatório.")
        if len(texto) > self.NOME_MAX:
            raise ErroValidacao(f"O nome deve ter no máximo {self.NOME_MAX} caracteres.")
        self._nome = texto

    @property
    def descricao(self) -> str:
        return self._descricao

    @descricao.setter
    def descricao(self, valor: str | None) -> None:
        texto = str(valor or "").strip()
        if len(texto) > self.DESCRICAO_MAX:
            raise ErroValidacao(f"A descrição deve ter no máximo {self.DESCRICAO_MAX} caracteres.")
        self._descricao = texto

    @property
    def preco(self) -> Decimal:
        return self._preco

    @preco.setter
    def preco(self, valor) -> None:
        try:
            if isinstance(valor, str):
                valor = valor.replace("R$", "").strip()
                if "," in valor:  # formato brasileiro: 1.234,56
                    valor = valor.replace(".", "").replace(",", ".")
            preco = Decimal(str(valor)).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError, TypeError):
            raise ErroValidacao(f"Preço inválido: {valor!r}.") from None
        if not preco.is_finite() or preco <= 0:
            raise ErroValidacao("O preço deve ser maior que zero.")
        self._preco = preco

    @property
    def preco_formatado(self) -> str:
        inteiro, centavos = f"{self._preco:.2f}".split(".")
        inteiro = f"{int(inteiro):,}".replace(",", ".")
        return f"R$ {inteiro},{centavos}"

    @property
    def disponibilidade(self) -> Disponibilidade:
        return self._disponibilidade

    @disponibilidade.setter
    def disponibilidade(self, valor) -> None:
        self._disponibilidade = Disponibilidade.converter(valor)

    @property
    def disponibilidade_atual(self) -> Disponibilidade:
        """Disponibilidade apresentada ao cliente (RN03).

        O produto é indisponível se estiver marcado assim ou se todas as suas
        variações estiverem indisponíveis.
        """
        if self._disponibilidade is Disponibilidade.INDISPONIVEL:
            return Disponibilidade.INDISPONIVEL
        if self._variacoes and all(
            v.disponibilidade is Disponibilidade.INDISPONIVEL for v in self._variacoes
        ):
            return Disponibilidade.INDISPONIVEL
        return self._disponibilidade

    @property
    def esta_disponivel(self) -> bool:
        return self.disponibilidade_atual is not Disponibilidade.INDISPONIVEL

    # ------------------------------------------------------------ publicação
    @property
    def publicado(self) -> bool:
        return self._publicado

    def publicar(self) -> None:
        """Torna o produto consultável no WhatsApp (RN01, RF03)."""
        if not self._imagens:
            raise ErroValidacao("O produto precisa de ao menos uma imagem para ser publicado.")
        self._publicado = True

    def despublicar(self) -> None:
        """Retira o produto de circulação; o código permanece reservado (UC06 – A3)."""
        self._publicado = False

    # --------------------------------------------------------------- imagens
    @property
    def imagens(self) -> tuple:
        return tuple(sorted(self._imagens))

    def adicionar_imagem(self, arquivo: str, ordem_exibicao: int | None = None) -> Imagem:
        if ordem_exibicao is None:
            ordem_exibicao = max((i.ordem_exibicao for i in self._imagens), default=0) + 1
        imagem = Imagem(arquivo, ordem_exibicao)
        if imagem in self._imagens:
            raise ErroValidacao(f"A imagem {imagem.arquivo} já está associada ao produto.")
        self._imagens.append(imagem)
        return imagem

    def remover_imagem(self, arquivo: str) -> None:
        imagem = next((i for i in self._imagens if i.arquivo == str(arquivo).strip()), None)
        if imagem is None:
            raise ErroValidacao(f"Imagem não encontrada: {arquivo}.")
        if self._publicado and len(self._imagens) == 1:
            raise ErroValidacao("Produto publicado deve manter ao menos uma imagem (RF03).")
        self._imagens.remove(imagem)

    # -------------------------------------------------------------- variações
    @property
    def variacoes(self) -> tuple:
        return tuple(self._variacoes)

    def adicionar_variacao(
        self, tamanho: str, cor: str, disponibilidade=Disponibilidade.DISPONIVEL
    ) -> Variacao:
        variacao = Variacao(tamanho, cor, disponibilidade)
        if variacao in self._variacoes:
            raise ErroValidacao(f"A variação {variacao.tamanho}/{variacao.cor} já existe.")
        self._variacoes.append(variacao)
        return variacao

    def obter_variacao(self, tamanho: str, cor: str) -> Variacao:
        procurada = Variacao(tamanho, cor)
        for variacao in self._variacoes:
            if variacao == procurada:
                return variacao
        raise ErroValidacao(f"Variação {procurada.tamanho}/{procurada.cor} não cadastrada.")

    def remover_variacao(self, tamanho: str, cor: str) -> None:
        self._variacoes.remove(self.obter_variacao(tamanho, cor))

    @property
    def tamanhos(self) -> list:
        return list(dict.fromkeys(v.tamanho for v in self._variacoes))

    @property
    def cores(self) -> list:
        return list(dict.fromkeys(v.cor for v in self._variacoes))

    # ------------------------------------------------------- métodos especiais
    def __eq__(self, outro: object) -> bool:
        if not isinstance(outro, Produto):
            return NotImplemented
        return self._codigo == outro._codigo

    def __hash__(self) -> int:
        return hash(self._codigo)

    def __str__(self) -> str:
        return f"[{self._codigo}] {self._nome} – {self.preco_formatado} ({self.disponibilidade_atual.rotulo})"

    def __repr__(self) -> str:
        return f"Produto(codigo={self._codigo!r}, nome={self._nome!r}, preco=Decimal('{self._preco}'))"
