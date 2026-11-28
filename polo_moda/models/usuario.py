"""Usuários internos e perfis de acesso (Figura 10, RF18, Quadro 15).

No modelo conceitual, ``Usuario`` possui o atributo ``perfil``. Na implementação,
cada perfil virou uma subclasse concreta de ``Usuario`` (Administrador,
Atendente e Gestor). As permissões são métodos sobrescritos em cada subclasse
(polimorfismo), o que elimina cadeias de ``if perfil == ...`` espalhadas pelo
código. A alteração está registrada em docs/alteracoes.md (ALT-IMP-02).
"""

import hashlib
import hmac
import re
import secrets
from abc import ABC, abstractmethod

from polo_moda.exceptions import ErroPermissaoNegada, ErroValidacao
from polo_moda.models.base import IdentificavelMixin, Pessoa
from polo_moda.models.enums import Perfil


class Usuario(Pessoa, IdentificavelMixin, ABC):
    """Usuário interno autenticado no painel (abstrato)."""

    SENHA_MIN = 6
    ITERACOES_HASH = 100_000
    _PADRAO_LOGIN = re.compile(r"^[a-z0-9._]{3,30}$")

    def __init__(
        self,
        nome: str,
        login: str,
        senha: str | None = None,
        *,
        senha_hash: str | None = None,
        ativo: bool = True,
        id: int | None = None,
    ) -> None:
        super().__init__(nome)
        self._login = self._validar_login(login)
        if senha_hash is not None:
            self._senha_hash = senha_hash
        elif senha is not None:
            self.definir_senha(senha)
        else:
            raise ErroValidacao("Informe a senha do usuário.")
        self.ativo = ativo
        if id is not None:
            self.atribuir_id(id)

    # ----------------------------------------------------------------- dados
    @classmethod
    def _validar_login(cls, valor: str) -> str:
        texto = str(valor or "").strip().lower()
        if not cls._PADRAO_LOGIN.match(texto):
            raise ErroValidacao(
                "Login inválido: use de 3 a 30 letras minúsculas, números, ponto ou sublinhado."
            )
        return texto

    @property
    def login(self) -> str:
        """Somente leitura: o login identifica o usuário (``__eq__``/``__hash__``)."""
        return self._login

    @property
    def ativo(self) -> bool:
        return self._ativo

    @ativo.setter
    def ativo(self, valor: bool) -> None:
        self._ativo = bool(valor)

    @property
    def senha_hash(self) -> str:
        """Somente leitura: a senha em texto puro nunca é armazenada (RNF03)."""
        return self._senha_hash

    def definir_senha(self, senha: str) -> None:
        if not isinstance(senha, str) or len(senha) < self.SENHA_MIN:
            raise ErroValidacao(f"A senha deve ter pelo menos {self.SENHA_MIN} caracteres.")
        sal = secrets.token_hex(16)
        resumo = self._calcular_hash(senha, sal, self.ITERACOES_HASH)
        self._senha_hash = f"pbkdf2_sha256${self.ITERACOES_HASH}${sal}${resumo}"

    def verificar_senha(self, senha: str) -> bool:
        try:
            _, iteracoes, sal, resumo = self._senha_hash.split("$")
            calculado = self._calcular_hash(str(senha), sal, int(iteracoes))
        except (ValueError, TypeError):
            return False
        return hmac.compare_digest(calculado, resumo)

    @staticmethod
    def _calcular_hash(senha: str, sal: str, iteracoes: int) -> str:
        return hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), bytes.fromhex(sal), iteracoes).hex()

    # ------------------------------------------------------------ permissões
    @property
    @abstractmethod
    def perfil(self) -> Perfil:
        """Perfil de acesso representado pela subclasse."""

    def pode_manter_catalogo(self) -> bool:
        """Cadastrar e editar produto, preço, imagens e variações."""
        return False

    def pode_alterar_disponibilidade(self) -> bool:
        return False

    def pode_atender(self) -> bool:
        """Visualizar e assumir conversas da fila e registrar recebimento."""
        return False

    def pode_consultar_registros(self) -> bool:
        return False

    def pode_gerenciar_usuarios(self) -> bool:
        return False

    def exigir(self, permitido: bool, acao: str) -> None:
        """Lança ``ErroPermissaoNegada`` quando a permissão não é concedida."""
        if not self.ativo:
            raise ErroPermissaoNegada("Usuário inativo.")
        if not permitido:
            raise ErroPermissaoNegada(f"O perfil {self.perfil.rotulo} não pode {acao}.")

    # ------------------------------------------------------- métodos especiais
    def identificacao(self) -> str:
        return f"{self.nome} ({self.perfil.rotulo})"

    def __eq__(self, outro: object) -> bool:
        if not isinstance(outro, Usuario):
            return NotImplemented
        return self._login == outro._login

    def __hash__(self) -> int:
        return hash(self._login)

    def __repr__(self) -> str:
        return f"{type(self).__name__}(login={self._login!r}, nome={self.nome!r})"


class Administrador(Usuario):
    """Responsável pelo catálogo e pelos usuários: possui todas as permissões."""

    @property
    def perfil(self) -> Perfil:
        return Perfil.ADMINISTRADOR

    def pode_manter_catalogo(self) -> bool:
        return True

    def pode_alterar_disponibilidade(self) -> bool:
        return True

    def pode_atender(self) -> bool:
        return True

    def pode_consultar_registros(self) -> bool:
        return True

    def pode_gerenciar_usuarios(self) -> bool:
        return True


class Atendente(Usuario):
    """Atende a fila e altera apenas a disponibilidade (RN07, US09)."""

    @property
    def perfil(self) -> Perfil:
        return Perfil.ATENDENTE

    def pode_alterar_disponibilidade(self) -> bool:
        return True

    def pode_atender(self) -> bool:
        return True


class Gestor(Usuario):
    """Acompanha os registros de atendimento (US07, UC07)."""

    @property
    def perfil(self) -> Perfil:
        return Perfil.GESTOR

    def pode_consultar_registros(self) -> bool:
        return True


CLASSE_POR_PERFIL: dict[Perfil, type[Administrador] | type[Atendente] | type[Gestor]] = {
    Perfil.ADMINISTRADOR: Administrador,
    Perfil.ATENDENTE: Atendente,
    Perfil.GESTOR: Gestor,
}


def criar_usuario(perfil, nome: str, login: str, senha: str | None = None, **kwargs) -> Usuario:
    """Fábrica que instancia a subclasse correspondente ao perfil."""
    return CLASSE_POR_PERFIL[Perfil.converter(perfil)](nome, login, senha, **kwargs)
