"""Gerenciamento do catálogo de produtos (RF01–RF08, RF15, UC05, UC06)."""

from collections.abc import Iterable

from polo_moda.exceptions import (
    ErroCodigoDuplicado,
    ErroProdutoNaoEncontrado,
    ErroValidacao,
)
from polo_moda.models import Disponibilidade, Produto, Usuario
from polo_moda.persistence.repositorios import RepositorioProdutos
from polo_moda.services.classificador import normalizar_texto
from polo_moda.services.formatador import FormatadorResposta


class ServicoCatalogo:
    """Regras de manutenção e consulta do catálogo.

    Toda alteração exige usuário autenticado; preço, imagens, variações e dados
    cadastrais são restritos ao Administrador, e a disponibilidade pode ser
    alterada também pelo Atendente (RN07). Cada operação grava o produto
    imediatamente, de modo que a consulta seguinte usa os dados atuais (RN04).
    """

    def __init__(self, produtos: RepositorioProdutos, formatador: FormatadorResposta | None = None) -> None:
        self._produtos = produtos
        self._formatador = formatador or FormatadorResposta()

    # ------------------------------------------------------------- cadastro
    def cadastrar_produto(self, usuario: Usuario, produto: Produto, publicar: bool = True) -> Produto:
        """RF01, RF07, RN01: valida permissão, unicidade do código e imagem obrigatória."""
        usuario.exigir(usuario.pode_manter_catalogo(), "cadastrar produtos")
        if produto.id is not None:
            raise ErroValidacao("Produto já cadastrado; use a edição.")
        if self._produtos.obter(produto.codigo) is not None:
            raise ErroCodigoDuplicado(
                f"O código {produto.codigo} já está em uso (inclusive por produto despublicado)."
            )
        if publicar:
            produto.publicar()
        return self._produtos.salvar(produto)

    def editar_produto(
        self,
        usuario: Usuario,
        codigo: str,
        *,
        nome: str | None = None,
        descricao: str | None = None,
        preco=None,
    ) -> Produto:
        """RF02 e RF04: altera dados cadastrais e preço vigente."""
        usuario.exigir(usuario.pode_manter_catalogo(), "editar produtos")
        produto = self.obter(codigo)
        if nome is not None:
            produto.nome = nome
        if descricao is not None:
            produto.descricao = descricao
        if preco is not None:
            produto.preco = preco
        return self._produtos.salvar(produto)

    def alterar_disponibilidade(
        self,
        usuario: Usuario,
        codigo: str,
        disponibilidade,
        tamanho: str | None = None,
        cor: str | None = None,
    ) -> Produto:
        """RF06 / UC05: produto inteiro ou uma variação (tamanho + cor)."""
        usuario.exigir(usuario.pode_alterar_disponibilidade(), "alterar a disponibilidade")
        produto = self.obter(codigo)
        if tamanho is None and cor is None:
            produto.disponibilidade = disponibilidade
        elif tamanho is not None and cor is not None:
            produto.obter_variacao(tamanho, cor).disponibilidade = disponibilidade
        else:
            raise ErroValidacao("Para alterar uma variação, informe tamanho e cor.")
        return self._produtos.salvar(produto)

    def adicionar_imagem(
        self, usuario: Usuario, codigo: str, arquivo: str, ordem: int | None = None
    ) -> Produto:
        usuario.exigir(usuario.pode_manter_catalogo(), "alterar imagens")
        produto = self.obter(codigo)
        produto.adicionar_imagem(arquivo, ordem)
        return self._produtos.salvar(produto)

    def remover_imagem(self, usuario: Usuario, codigo: str, arquivo: str) -> Produto:
        usuario.exigir(usuario.pode_manter_catalogo(), "alterar imagens")
        produto = self.obter(codigo)
        produto.remover_imagem(arquivo)
        return self._produtos.salvar(produto)

    def adicionar_variacao(
        self,
        usuario: Usuario,
        codigo: str,
        tamanho: str,
        cor: str,
        disponibilidade=Disponibilidade.DISPONIVEL,
    ) -> Produto:
        """RF05: tamanhos e cores comercializados."""
        usuario.exigir(usuario.pode_manter_catalogo(), "alterar variações")
        produto = self.obter(codigo)
        produto.adicionar_variacao(tamanho, cor, disponibilidade)
        return self._produtos.salvar(produto)

    def remover_variacao(self, usuario: Usuario, codigo: str, tamanho: str, cor: str) -> Produto:
        usuario.exigir(usuario.pode_manter_catalogo(), "alterar variações")
        produto = self.obter(codigo)
        produto.remover_variacao(tamanho, cor)
        return self._produtos.salvar(produto)

    def publicar(self, usuario: Usuario, codigo: str) -> Produto:
        usuario.exigir(usuario.pode_manter_catalogo(), "publicar produtos")
        produto = self.obter(codigo)
        produto.publicar()
        return self._produtos.salvar(produto)

    def despublicar(self, usuario: Usuario, codigo: str) -> Produto:
        """UC06 – A3: retira de circulação mantendo o código reservado."""
        usuario.exigir(usuario.pode_manter_catalogo(), "despublicar produtos")
        produto = self.obter(codigo)
        produto.despublicar()
        return self._produtos.salvar(produto)

    def excluir_produto(self, usuario: Usuario, codigo: str) -> None:
        """Exclusão física, permitida apenas se o produto nunca foi consultado (RF07)."""
        usuario.exigir(usuario.pode_manter_catalogo(), "excluir produtos")
        self._produtos.excluir(codigo)

    # -------------------------------------------------------------- consulta
    def obter(self, codigo: str) -> Produto:
        produto = self._produtos.obter(codigo)
        if produto is None:
            raise ErroProdutoNaoEncontrado(f"Produto {codigo} não encontrado.")
        return produto

    def consultar_por_codigo(self, codigo: str) -> Produto:
        """RF08 / RN02: valida o código e retorna somente produto publicado."""
        try:
            codigo = Produto.normalizar_codigo(codigo)
        except ErroValidacao:
            raise ErroProdutoNaoEncontrado(f"Código inválido: {codigo!r}.") from None
        produto = self._produtos.obter(codigo)
        if produto is None or not produto.publicado:
            raise ErroProdutoNaoEncontrado(f"Produto {codigo} não localizado.")
        return produto

    def buscar(
        self, usuario: Usuario, termo: str = "", disponibilidade=None, publicado: bool | None = None
    ) -> list[Produto]:
        """RF15: busca por nome ou código e filtra por disponibilidade/publicação."""
        usuario.exigir(
            usuario.pode_manter_catalogo() or usuario.pode_alterar_disponibilidade(), "acessar o catálogo"
        )
        termo_normalizado = normalizar_texto(termo)
        filtro_disp = Disponibilidade.converter(disponibilidade) if disponibilidade is not None else None
        resultado = []
        for produto in self._produtos.listar():
            if termo_normalizado and termo_normalizado not in normalizar_texto(
                f"{produto.codigo} {produto.nome}"
            ):
                continue
            if filtro_disp is not None and produto.disponibilidade_atual is not filtro_disp:
                continue
            if publicado is not None and produto.publicado != publicado:
                continue
            resultado.append(produto)
        return resultado

    def pre_visualizar(self, usuario: Usuario, codigo: str) -> list[str]:
        """UC06, passo 5: prévia da mensagem que o cliente receberá."""
        usuario.exigir(
            usuario.pode_manter_catalogo() or usuario.pode_alterar_disponibilidade(), "acessar o catálogo"
        )
        produto = self.obter(codigo)
        return [self._formatador.bloco_produto(produto)] + [f"[imagem] {i.arquivo}" for i in produto.imagens]

    def produtos_publicados(self) -> Iterable[Produto]:
        return self._produtos.listar(apenas_publicados=True)
