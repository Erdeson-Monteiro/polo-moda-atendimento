"""Conexão com o banco de dados SQLite."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

ARQUIVO_SCHEMA = Path(__file__).with_name("schema.sql")


class BancoDeDados:
    """Encapsula a conexão SQLite e a criação da estrutura.

    Pode ser usado como gerenciador de contexto (``with BancoDeDados(...) as banco``),
    o que garante o fechamento da conexão. Use ``":memory:"`` nos testes.
    """

    def __init__(self, caminho: str | Path = ":memory:") -> None:
        self._caminho = str(caminho)
        self._conexao: sqlite3.Connection | None = None

    @property
    def caminho(self) -> str:
        return self._caminho

    @property
    def conexao(self) -> sqlite3.Connection:
        if self._conexao is None:
            if self._caminho != ":memory:":
                Path(self._caminho).parent.mkdir(parents=True, exist_ok=True)
            self._conexao = sqlite3.connect(self._caminho)
            self._conexao.row_factory = sqlite3.Row
            self._conexao.execute("PRAGMA foreign_keys = ON")
        return self._conexao

    def criar_estrutura(self) -> None:
        """Executa o script ``schema.sql`` (idempotente)."""
        self.conexao.executescript(ARQUIVO_SCHEMA.read_text(encoding="utf-8"))

    @contextmanager
    def transacao(self) -> Iterator[sqlite3.Connection]:
        """Executa um bloco como transação: confirma no sucesso, desfaz no erro."""
        conexao = self.conexao
        try:
            yield conexao
            conexao.commit()
        except Exception:
            conexao.rollback()
            raise

    def consultar(self, sql: str, parametros: tuple = ()) -> list:
        return self.conexao.execute(sql, parametros).fetchall()

    def fechar(self) -> None:
        if self._conexao is not None:
            self._conexao.close()
            self._conexao = None

    def __enter__(self) -> "BancoDeDados":
        return self

    def __exit__(self, *exc) -> None:
        self.fechar()

    def __repr__(self) -> str:
        return f"BancoDeDados(caminho={self._caminho!r})"
