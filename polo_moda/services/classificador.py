"""Identificação da necessidade do cliente (RF10)."""

import re
import unicodedata

from polo_moda.models.enums import Necessidade


def normalizar_texto(texto: str) -> str:
    """Minúsculas, sem acentos e com espaços simples."""
    sem_acento = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(sem_acento.lower().split())


class ClassificadorNecessidade:
    """Classifica a mensagem por palavras-chave e extrai o código do produto.

    O MVP não usa inteligência artificial (fora do escopo, seção 3.6); as
    opções numéricas do menu (2 = atendente, 3 = comprar) também são aceitas.
    Ordem de prioridade: compra > atendente > código > encerrar.
    """

    OPCAO_NOVO_CODIGO = "1"
    OPCAO_ATENDENTE = "2"
    OPCAO_COMPRAR = "3"
    PALAVRAS_COMPRA = ("quero comprar", "comprar", "compra", "pagar", "pagamento", "pix", "fechar pedido")
    PALAVRAS_ATENDENTE = ("atendente", "humano", "pessoa", "vendedor", "falar com alguem", "falar com voce")
    PALAVRAS_ENCERRAR = ("sair", "encerrar", "tchau", "obrigado", "obrigada", "valeu")
    PADRAO_CODIGO = re.compile(r"\b([a-z]{1,4}-\d{2,6}|\d{3,8})\b")

    def extrair_codigo(self, texto: str) -> str | None:
        encontrado = self.PADRAO_CODIGO.search(normalizar_texto(texto))
        return encontrado.group(1).upper() if encontrado else None

    def classificar(self, texto: str) -> tuple[Necessidade, str | None]:
        normalizado = normalizar_texto(texto)
        codigo = self.extrair_codigo(normalizado)
        if normalizado == self.OPCAO_COMPRAR or self._contem(normalizado, self.PALAVRAS_COMPRA):
            return Necessidade.COMPRAR, codigo
        if normalizado == self.OPCAO_ATENDENTE or self._contem(normalizado, self.PALAVRAS_ATENDENTE):
            return Necessidade.FALAR_ATENDENTE, codigo
        if codigo or normalizado == self.OPCAO_NOVO_CODIGO:
            return Necessidade.CONSULTAR_PRODUTO, codigo
        if self._contem(normalizado, self.PALAVRAS_ENCERRAR):
            return Necessidade.ENCERRAR, None
        return Necessidade.DESCONHECIDA, None

    @staticmethod
    def _contem(texto: str, palavras) -> bool:
        return any(re.search(rf"\b{re.escape(p)}\b", texto) for p in palavras)
