"""Entidade Imagem (Figura 10): arquivo e ordem de exibição."""

from pathlib import PurePath

from polo_moda.exceptions import ErroValidacao


class Imagem:
    """Fotografia de um produto.

    Faz parte do produto por composição: é criada por ``Produto.adicionar_imagem``
    e deixa de existir quando o produto é excluído. O arquivo identifica a
    imagem e é somente leitura; a ordem de exibição pode ser alterada.
    """

    EXTENSOES_VALIDAS = frozenset({".jpg", ".jpeg", ".png", ".webp"})

    def __init__(self, arquivo: str, ordem_exibicao: int = 1) -> None:
        self._arquivo = self._validar_arquivo(arquivo)
        self.ordem_exibicao = ordem_exibicao

    @classmethod
    def _validar_arquivo(cls, valor: str) -> str:
        texto = str(valor or "").strip()
        if not texto:
            raise ErroValidacao("O arquivo da imagem é obrigatório.")
        if PurePath(texto).suffix.lower() not in cls.EXTENSOES_VALIDAS:
            validas = ", ".join(sorted(cls.EXTENSOES_VALIDAS))
            raise ErroValidacao(f"Formato de imagem inválido ({texto}). Use: {validas}.")
        return texto

    @property
    def arquivo(self) -> str:
        return self._arquivo

    @property
    def ordem_exibicao(self) -> int:
        return self._ordem_exibicao

    @ordem_exibicao.setter
    def ordem_exibicao(self, valor: int) -> None:
        if not isinstance(valor, int) or isinstance(valor, bool) or valor < 1:
            raise ErroValidacao("A ordem de exibição deve ser um inteiro maior ou igual a 1.")
        self._ordem_exibicao = valor

    def __eq__(self, outra: object) -> bool:
        if not isinstance(outra, Imagem):
            return NotImplemented
        return self._arquivo == outra._arquivo

    def __hash__(self) -> int:
        return hash(self._arquivo)

    def __lt__(self, outra: object) -> bool:
        """Permite ``sorted(imagens)`` pela ordem de exibição."""
        if not isinstance(outra, Imagem):
            return NotImplemented
        return (self._ordem_exibicao, self._arquivo) < (outra._ordem_exibicao, outra._arquivo)

    def __repr__(self) -> str:
        return f"Imagem(arquivo={self._arquivo!r}, ordem_exibicao={self._ordem_exibicao})"
