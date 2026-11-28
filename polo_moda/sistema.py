"""Montagem da aplicação: conecta banco, repositórios e serviços."""

from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from polo_moda.persistence import (
    BancoDeDados,
    RepositorioAtendimentos,
    RepositorioClientes,
    RepositorioProdutos,
    RepositorioUsuarios,
)
from polo_moda.services import (
    CanalMemoria,
    CanalMensagem,
    FormatadorResposta,
    ServicoAtendimento,
    ServicoAutenticacao,
    ServicoCatalogo,
    ServicoRegistros,
    ServicoUsuarios,
)

CAMINHO_BANCO_PADRAO = Path(__file__).resolve().parent.parent / "data" / "polo_moda.db"


class Sistema:
    """Ponto único de criação dos objetos (raiz de composição).

    O ``Sistema`` é dono do banco de dados e dos serviços (composição): ao ser
    fechado, encerra a conexão. Pode ser usado com ``with``.
    """

    def __init__(
        self,
        caminho_banco: str | Path = ":memory:",
        canal: CanalMensagem | None = None,
        relogio: Callable[[], datetime] | None = None,
        tempo_sessao: timedelta = timedelta(minutes=15),
    ) -> None:
        self.banco = BancoDeDados(caminho_banco)
        self.banco.criar_estrutura()
        self.canal = canal or CanalMemoria()
        formatador = FormatadorResposta()

        self.repo_usuarios = RepositorioUsuarios(self.banco)
        self.repo_produtos = RepositorioProdutos(self.banco)
        self.repo_clientes = RepositorioClientes(self.banco)
        self.repo_atendimentos = RepositorioAtendimentos(
            self.banco, self.repo_clientes, self.repo_usuarios, self.repo_produtos
        )

        self.autenticacao = ServicoAutenticacao(self.repo_usuarios, tempo_sessao, relogio)
        self.usuarios = ServicoUsuarios(self.repo_usuarios)
        self.catalogo = ServicoCatalogo(self.repo_produtos, formatador)
        self.atendimento = ServicoAtendimento(
            self.repo_atendimentos,
            self.repo_clientes,
            self.catalogo,
            self.canal,
            formatador=formatador,
            relogio=relogio,
        )
        self.registros = ServicoRegistros(self.repo_atendimentos)

    def fechar(self) -> None:
        self.banco.fechar()

    def __enter__(self) -> "Sistema":
        return self

    def __exit__(self, *exc) -> None:
        self.fechar()

    def __repr__(self) -> str:
        return f"Sistema(banco={self.banco.caminho!r})"
