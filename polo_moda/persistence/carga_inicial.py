"""Carga inicial de usuários e produtos a partir de um arquivo JSON."""

import json
from pathlib import Path

from polo_moda.models import Produto, criar_usuario
from polo_moda.persistence.repositorios import RepositorioProdutos, RepositorioUsuarios

ARQUIVO_PADRAO = Path(__file__).resolve().parent.parent.parent / "data" / "dados_iniciais.json"


def carregar_dados_iniciais(
    usuarios: RepositorioUsuarios, produtos: RepositorioProdutos, arquivo: str | Path = ARQUIVO_PADRAO
) -> dict:
    """Insere os registros do JSON que ainda não existem (idempotente).

    Retorna a quantidade de usuários e produtos inseridos.
    """
    dados = json.loads(Path(arquivo).read_text(encoding="utf-8"))
    inseridos = {"usuarios": 0, "produtos": 0}

    for item in dados.get("usuarios", []):
        if usuarios.obter(item["login"]) is None:
            usuarios.salvar(criar_usuario(item["perfil"], item["nome"], item["login"], item["senha"]))
            inseridos["usuarios"] += 1

    for item in dados.get("produtos", []):
        if produtos.obter(item["codigo"]) is not None:
            continue
        produto = Produto(
            item["codigo"],
            item["nome"],
            item["preco"],
            item.get("descricao", ""),
            item.get("disponibilidade", "DISPONIVEL"),
        )
        for variacao in item.get("variacoes", []):
            produto.adicionar_variacao(
                variacao["tamanho"], variacao["cor"], variacao.get("disponibilidade", "DISPONIVEL")
            )
        for arquivo_imagem in item.get("imagens", []):
            produto.adicionar_imagem(arquivo_imagem)
        if item.get("publicado", True):
            produto.publicar()
        produtos.salvar(produto)
        inseridos["produtos"] += 1
    return inseridos
