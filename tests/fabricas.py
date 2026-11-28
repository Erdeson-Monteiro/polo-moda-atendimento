"""Funções auxiliares para criar objetos válidos nos testes."""

from datetime import datetime, timedelta

from polo_moda.models import Administrador, Atendente, Cliente, Gestor, Produto
from polo_moda.services import CanalMemoria
from polo_moda.sistema import Sistema

NUMERO = "99 98888-7777"


class RelogioFalso:
    """Relógio controlável para testar expiração de sessão e inatividade."""

    def __init__(self, inicio: datetime = datetime(2026, 11, 20, 10, 0)) -> None:
        self.agora = inicio

    def __call__(self) -> datetime:
        return self.agora

    def avancar(self, **kwargs) -> None:
        self.agora += timedelta(**kwargs)


def novo_produto(  # noqa: PLR0917 - fábrica de teste com valores padrão
    codigo="1042",
    nome="Camisa Polo Aurora",
    preco="129.90",
    imagens=("polo.jpg",),
    variacoes=(("M", "Azul"),),
    publicar=True,
) -> Produto:
    produto = Produto(codigo, nome, preco, "Camisa polo em piquet")
    for arquivo in imagens:
        produto.adicionar_imagem(arquivo)
    for tamanho, cor in variacoes:
        produto.adicionar_variacao(tamanho, cor)
    if publicar:
        produto.publicar()
    return produto


def admin(login="admin") -> Administrador:
    return Administrador("Ana Admin", login, "senha123")


def atendente(login="atendente") -> Atendente:
    return Atendente("Beto Atendente", login, "senha123")


def gestor(login="gestor") -> Gestor:
    return Gestor("Carla Gestora", login, "senha123")


def cliente(numero=NUMERO) -> Cliente:
    return Cliente(numero)


def sistema_com_dados(relogio=None):
    """Sistema em memória com um usuário de cada perfil e dois produtos publicados."""
    canal = CanalMemoria()
    sistema = Sistema(":memory:", canal=canal, relogio=relogio)
    usuarios = {
        "admin": sistema.repo_usuarios.salvar(admin()),
        "atendente": sistema.repo_usuarios.salvar(atendente()),
        "gestor": sistema.repo_usuarios.salvar(gestor()),
    }
    sistema.repo_produtos.salvar(novo_produto())
    sistema.repo_produtos.salvar(
        novo_produto("1043", "Bermuda Sarja", "149.90", ("bermuda.jpg",), (("42", "Bege"),))
    )
    return sistema, canal, usuarios
