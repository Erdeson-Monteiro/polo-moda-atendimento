"""Cadastro de usuários e atribuição de perfis (RF18)."""

from polo_moda.exceptions import ErroRegistroNaoEncontrado, ErroValidacao
from polo_moda.models import Usuario, criar_usuario
from polo_moda.persistence.repositorios import RepositorioUsuarios


class ServicoUsuarios:
    """Somente o Administrador cadastra usuários e atribui perfis (Quadro 15)."""

    def __init__(self, usuarios: RepositorioUsuarios) -> None:
        self._usuarios = usuarios

    def cadastrar(self, solicitante: Usuario, perfil, nome: str, login: str, senha: str) -> Usuario:
        solicitante.exigir(solicitante.pode_gerenciar_usuarios(), "cadastrar usuários")
        novo = criar_usuario(perfil, nome, login, senha)
        if self._usuarios.obter(novo.login) is not None:
            raise ErroValidacao(f"O login '{novo.login}' já está cadastrado.")
        return self._usuarios.salvar(novo)

    def listar(self, solicitante: Usuario) -> list[Usuario]:
        solicitante.exigir(solicitante.pode_gerenciar_usuarios(), "listar usuários")
        return self._usuarios.listar()

    def alterar_ativo(self, solicitante: Usuario, login: str, ativo: bool) -> Usuario:
        solicitante.exigir(solicitante.pode_gerenciar_usuarios(), "alterar usuários")
        usuario = self._usuarios.obter(login)
        if usuario is None:
            raise ErroRegistroNaoEncontrado(f"Usuário '{login}' não encontrado.")
        if usuario == solicitante and not ativo:
            raise ErroValidacao("O administrador não pode desativar a própria conta.")
        usuario.ativo = ativo
        return self._usuarios.salvar(usuario)
