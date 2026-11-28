"""Autenticação e sessão dos usuários internos (RF18, UC08, RNF03)."""

import secrets
from collections.abc import Callable
from datetime import datetime, timedelta

from polo_moda.exceptions import ErroCredenciaisInvalidas, ErroSessaoExpirada
from polo_moda.models import Administrador, Usuario
from polo_moda.persistence.repositorios import RepositorioUsuarios

Relogio = Callable[[], datetime]


class Sessao:
    """Sessão autenticada com expiração por inatividade (RNF03)."""

    def __init__(self, usuario: Usuario, tempo_limite: timedelta, relogio: Relogio = datetime.now) -> None:
        self._usuario = usuario
        self._tempo_limite = tempo_limite
        self._relogio = relogio
        self._token = secrets.token_urlsafe(24)
        self._ultimo_acesso = relogio()
        self._encerrada = False

    @property
    def token(self) -> str:
        return self._token

    @property
    def ativa(self) -> bool:
        return not self._encerrada and self._relogio() - self._ultimo_acesso <= self._tempo_limite

    def usuario_autenticado(self) -> Usuario:
        """Retorna o usuário e renova o prazo da sessão.

        É um método (e não uma propriedade) porque altera o estado: cada uso
        conta como atividade. Lança ``ErroSessaoExpirada`` se o prazo acabou.
        """
        if not self.ativa:
            self._encerrada = True
            raise ErroSessaoExpirada("Sessão expirada. Faça login novamente.")
        self._ultimo_acesso = self._relogio()
        return self._usuario

    def encerrar(self) -> None:
        self._encerrada = True

    def __repr__(self) -> str:
        return f"Sessao(usuario={self._usuario.login!r}, ativa={self.ativa})"


class ServicoAutenticacao:
    """Valida credenciais sem revelar qual dado está incorreto (UC08)."""

    MENSAGEM_ERRO = "Login ou senha inválidos."

    def __init__(
        self,
        usuarios: RepositorioUsuarios,
        tempo_limite: timedelta = timedelta(minutes=15),
        relogio: Relogio | None = None,
    ) -> None:
        self._usuarios = usuarios
        self._tempo_limite = tempo_limite
        self._relogio = relogio or datetime.now
        self._usuario_ficticio = Administrador("Usuário fictício", "ficticio", secrets.token_hex(8))

    def autenticar(self, login: str, senha: str) -> Sessao:
        usuario = self._usuarios.obter(login or "")
        if usuario is None:
            # Calcula um hash mesmo sem usuário, para que o tempo de resposta não
            # revele quais logins existem.
            self._usuario_ficticio.verificar_senha(senha or "")
            raise ErroCredenciaisInvalidas(self.MENSAGEM_ERRO)
        if not usuario.verificar_senha(senha or "") or not usuario.ativo:
            raise ErroCredenciaisInvalidas(self.MENSAGEM_ERRO)
        return Sessao(usuario, self._tempo_limite, self._relogio)
