"""Classes base reutilizadas pelas entidades do domínio."""

from abc import ABC, abstractmethod

from polo_moda.exceptions import ErroValidacao


class IdentificavelMixin:
    """Mixin que fornece o identificador atribuído pela camada de persistência.

    É combinado por herança múltipla com outras classes (por exemplo,
    ``Cliente(Pessoa, IdentificavelMixin)``). O identificador só pode ser
    atribuído uma vez, o que impede que um objeto troque de registro no banco.
    """

    @property
    def id(self) -> int | None:
        return getattr(self, "_id", None)

    def atribuir_id(self, valor: int) -> None:
        if not isinstance(valor, int) or isinstance(valor, bool) or valor <= 0:
            raise ErroValidacao("O identificador deve ser um inteiro positivo.")
        atual = self.id
        if atual is not None and atual != valor:
            raise ErroValidacao("O identificador já foi atribuído e não pode ser alterado.")
        self._id = valor


class Pessoa(ABC):
    """Abstração dos participantes do atendimento que possuem nome.

    ``Cliente`` (nome opcional) e ``Usuario`` (nome obrigatório) herdam desta
    classe, reaproveitando a validação do nome. ``identificacao`` é o contrato
    polimórfico usado em ``__str__``.
    """

    NOME_MAX = 100
    nome_obrigatorio = True

    def __init__(self, nome: str | None = None) -> None:
        self.nome = nome

    @property
    def nome(self) -> str | None:
        return self._nome

    @nome.setter
    def nome(self, valor: str | None) -> None:
        if valor is None or not str(valor).strip():
            if self.nome_obrigatorio:
                raise ErroValidacao("O nome é obrigatório.")
            self._nome = None
            return
        texto = " ".join(str(valor).split())
        if len(texto) > self.NOME_MAX:
            raise ErroValidacao(f"O nome deve ter no máximo {self.NOME_MAX} caracteres.")
        self._nome = texto

    @abstractmethod
    def identificacao(self) -> str:
        """Texto que identifica a pessoa nas telas e nos registros."""

    def __str__(self) -> str:
        return self.identificacao()
