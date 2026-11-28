"""Contrato abstrato dos repositórios (padrão Repository)."""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from polo_moda.persistence.database import BancoDeDados

T = TypeVar("T")


class Repositorio(ABC, Generic[T]):
    """Operações de persistência comuns a todas as entidades (CRUD).

    Os serviços dependem desta abstração, e não do SQLite diretamente; trocar o
    mecanismo de armazenamento exige apenas novas subclasses (RNF07).
    """

    def __init__(self, banco: BancoDeDados) -> None:
        self._banco = banco

    @abstractmethod
    def salvar(self, entidade: T) -> T:
        """Insere ou atualiza a entidade e devolve-a com o identificador atribuído."""

    @abstractmethod
    def obter(self, chave) -> T | None:
        """Retorna a entidade pela chave de negócio ou ``None``."""

    @abstractmethod
    def listar(self) -> list[T]:
        """Retorna todas as entidades."""

    @abstractmethod
    def excluir(self, chave) -> None:
        """Remove a entidade pela chave de negócio."""

    def __len__(self) -> int:
        return len(self.listar())

    def __contains__(self, chave) -> bool:
        return self.obter(chave) is not None
