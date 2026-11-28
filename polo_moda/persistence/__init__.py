"""Camada de persistência: SQLite, repositórios e carga inicial."""

from polo_moda.persistence.database import BancoDeDados
from polo_moda.persistence.repositorio import Repositorio
from polo_moda.persistence.repositorios import (
    RepositorioAtendimentos,
    RepositorioClientes,
    RepositorioProdutos,
    RepositorioUsuarios,
)

__all__ = [
    "BancoDeDados",
    "Repositorio",
    "RepositorioAtendimentos",
    "RepositorioClientes",
    "RepositorioProdutos",
    "RepositorioUsuarios",
]
