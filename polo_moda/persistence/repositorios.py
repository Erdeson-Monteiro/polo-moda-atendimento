"""Implementações SQLite dos repositórios."""

import sqlite3
from collections.abc import Iterable
from datetime import datetime
from decimal import Decimal
from typing import TypeVar

from polo_moda.exceptions import (
    ErroCodigoDuplicado,
    ErroProdutoReferenciado,
    ErroRegistroNaoEncontrado,
    ErroSistema,
    ErroValidacao,
)
from polo_moda.models import (
    Atendimento,
    Cliente,
    Disponibilidade,
    Mensagem,
    MotivoEncaminhamento,
    Perfil,
    Produto,
    RegistroRecebimento,
    StatusAtendimento,
    TipoRecebimento,
    Usuario,
    criar_usuario,
)
from polo_moda.persistence.database import BancoDeDados
from polo_moda.persistence.repositorio import Repositorio


def _data(texto: str | None) -> datetime | None:
    return datetime.fromisoformat(texto) if texto else None


def _id_inserido(cursor: sqlite3.Cursor) -> int:
    """Identificador gerado pelo ``INSERT`` (``AUTOINCREMENT``)."""
    if cursor.lastrowid is None:
        raise ErroSistema("O banco não retornou o identificador do registro inserido.")
    return cursor.lastrowid


T = TypeVar("T")


def _existente(entidade: T | None, descricao: str) -> T:
    """Garante que a referência lida do banco existe (integridade referencial)."""
    if entidade is None:
        raise ErroRegistroNaoEncontrado(f"Registro referenciado não encontrado: {descricao}.")
    return entidade


# --------------------------------------------------------------------- usuários
class RepositorioUsuarios(Repositorio[Usuario]):
    """Persistência de usuários; a chave de negócio é o login."""

    def salvar(self, usuario: Usuario) -> Usuario:
        dados = (usuario.nome, usuario.login, usuario.senha_hash, usuario.perfil.name, int(usuario.ativo))
        try:
            with self._banco.transacao() as con:
                if usuario.id is None:
                    cursor = con.execute(
                        "INSERT INTO usuarios (nome, login, senha_hash, perfil, ativo) "
                        "VALUES (?, ?, ?, ?, ?)",
                        dados,
                    )
                    novo_id = _id_inserido(cursor)
                else:
                    con.execute(
                        "UPDATE usuarios SET nome = ?, login = ?, senha_hash = ?, perfil = ?, ativo = ? "
                        "WHERE id = ?",
                        (*dados, usuario.id),
                    )
                    novo_id = usuario.id
        except sqlite3.IntegrityError:
            raise ErroValidacao(f"O login '{usuario.login}' já está cadastrado.") from None
        if usuario.id is None:
            usuario.atribuir_id(novo_id)
        return usuario

    def obter(self, login: str) -> Usuario | None:
        linhas = self._banco.consultar(
            "SELECT * FROM usuarios WHERE login = ?", (str(login).strip().lower(),)
        )
        return self._montar(linhas[0]) if linhas else None

    def obter_por_id(self, id_usuario: int) -> Usuario | None:
        linhas = self._banco.consultar("SELECT * FROM usuarios WHERE id = ?", (id_usuario,))
        return self._montar(linhas[0]) if linhas else None

    def listar(self) -> list[Usuario]:
        return [
            self._montar(linha) for linha in self._banco.consultar("SELECT * FROM usuarios ORDER BY nome")
        ]

    def excluir(self, login: str) -> None:
        try:
            with self._banco.transacao() as con:
                cursor = con.execute("DELETE FROM usuarios WHERE login = ?", (str(login).strip().lower(),))
        except sqlite3.IntegrityError:
            raise ErroValidacao(
                "Usuário possui atendimentos registrados; desative-o em vez de excluir."
            ) from None
        if cursor.rowcount == 0:
            raise ErroRegistroNaoEncontrado(f"Usuário '{login}' não encontrado.")

    @staticmethod
    def _montar(linha: sqlite3.Row) -> Usuario:
        return criar_usuario(
            Perfil[linha["perfil"]],
            linha["nome"],
            linha["login"],
            senha_hash=linha["senha_hash"],
            ativo=bool(linha["ativo"]),
            id=linha["id"],
        )


# --------------------------------------------------------------------- produtos
class RepositorioProdutos(Repositorio[Produto]):
    """Persistência do produto com suas variações e imagens (composição)."""

    def salvar(self, produto: Produto) -> Produto:
        dados = (
            produto.codigo,
            produto.nome,
            produto.descricao,
            int(produto.preco * 100),
            produto.disponibilidade.name,
            int(produto.publicado),
        )
        try:
            with self._banco.transacao() as con:
                if produto.id is None:
                    cursor = con.execute(
                        "INSERT INTO produtos "
                        "(codigo, nome, descricao, preco_centavos, disponibilidade, publicado) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        dados,
                    )
                    novo_id = _id_inserido(cursor)
                else:
                    con.execute(
                        "UPDATE produtos SET codigo = ?, nome = ?, descricao = ?, preco_centavos = ?, "
                        "disponibilidade = ?, publicado = ? WHERE id = ?",
                        (*dados, produto.id),
                    )
                    novo_id = produto.id
                # Os componentes são regravados: o produto é dono do ciclo de vida deles.
                con.execute("DELETE FROM variacoes WHERE produto_id = ?", (novo_id,))
                con.executemany(
                    "INSERT INTO variacoes (produto_id, tamanho, cor, disponibilidade) VALUES (?, ?, ?, ?)",
                    [(novo_id, v.tamanho, v.cor, v.disponibilidade.name) for v in produto.variacoes],
                )
                con.execute("DELETE FROM imagens WHERE produto_id = ?", (novo_id,))
                con.executemany(
                    "INSERT INTO imagens (produto_id, arquivo, ordem_exibicao) VALUES (?, ?, ?)",
                    [(novo_id, i.arquivo, i.ordem_exibicao) for i in produto.imagens],
                )
        except sqlite3.IntegrityError as erro:
            if "produtos.codigo" in str(erro):
                raise ErroCodigoDuplicado(f"O código {produto.codigo} já está em uso.") from None
            raise
        if produto.id is None:
            produto.atribuir_id(novo_id)
        return produto

    def obter(self, codigo: str) -> Produto | None:
        try:
            codigo = Produto.normalizar_codigo(codigo)
        except ErroValidacao:
            return None
        linhas = self._banco.consultar("SELECT * FROM produtos WHERE codigo = ?", (codigo,))
        return self._montar(linhas[0]) if linhas else None

    def obter_por_id(self, id_produto: int) -> Produto | None:
        linhas = self._banco.consultar("SELECT * FROM produtos WHERE id = ?", (id_produto,))
        return self._montar(linhas[0]) if linhas else None

    def listar(self, apenas_publicados: bool = False) -> list[Produto]:
        sql = (
            "SELECT * FROM produtos"
            + (" WHERE publicado = 1" if apenas_publicados else "")
            + " ORDER BY codigo"
        )
        return [self._montar(linha) for linha in self._banco.consultar(sql)]

    def esta_referenciado(self, codigo: str) -> bool:
        linhas = self._banco.consultar(
            "SELECT 1 FROM atendimento_produtos ap JOIN produtos p ON p.id = ap.produto_id "
            "WHERE p.codigo = ? LIMIT 1",
            (Produto.normalizar_codigo(codigo),),
        )
        return bool(linhas)

    def excluir(self, codigo: str) -> None:
        produto = self.obter(codigo)
        if produto is None:
            raise ErroRegistroNaoEncontrado(f"Produto {codigo} não encontrado.")
        if self.esta_referenciado(produto.codigo):
            raise ErroProdutoReferenciado(
                f"O produto {produto.codigo} foi consultado em atendimentos; "
                "despublique-o em vez de excluir (RF07)."
            )
        with self._banco.transacao() as con:
            con.execute("DELETE FROM produtos WHERE id = ?", (produto.id,))

    def _montar(self, linha: sqlite3.Row) -> Produto:
        produto = Produto(
            linha["codigo"],
            linha["nome"],
            Decimal(linha["preco_centavos"]) / 100,
            linha["descricao"],
            Disponibilidade[linha["disponibilidade"]],
            publicado=bool(linha["publicado"]),
            id=linha["id"],
        )
        for v in self._banco.consultar(
            "SELECT * FROM variacoes WHERE produto_id = ? ORDER BY id", (produto.id,)
        ):
            produto.adicionar_variacao(v["tamanho"], v["cor"], Disponibilidade[v["disponibilidade"]])
        for i in self._banco.consultar(
            "SELECT * FROM imagens WHERE produto_id = ? ORDER BY ordem_exibicao", (produto.id,)
        ):
            produto.adicionar_imagem(i["arquivo"], i["ordem_exibicao"])
        return produto


# --------------------------------------------------------------------- clientes
class RepositorioClientes(Repositorio[Cliente]):
    """Persistência de clientes; a chave de negócio é o número do WhatsApp."""

    def salvar(self, cliente: Cliente) -> Cliente:
        with self._banco.transacao() as con:
            if cliente.id is None:
                existente = con.execute(
                    "SELECT id FROM clientes WHERE numero_whatsapp = ?", (cliente.numero_whatsapp,)
                ).fetchone()
                if existente:
                    con.execute(
                        "UPDATE clientes SET nome = COALESCE(?, nome) WHERE id = ?",
                        (cliente.nome, existente["id"]),
                    )
                    novo_id = existente["id"]
                else:
                    novo_id = _id_inserido(
                        con.execute(
                            "INSERT INTO clientes (numero_whatsapp, nome) VALUES (?, ?)",
                            (cliente.numero_whatsapp, cliente.nome),
                        )
                    )
            else:
                con.execute("UPDATE clientes SET nome = ? WHERE id = ?", (cliente.nome, cliente.id))
                novo_id = cliente.id
        if cliente.id is None:
            cliente.atribuir_id(novo_id)
        return cliente

    def obter(self, numero: str) -> Cliente | None:
        try:
            numero = Cliente.normalizar_numero(numero)
        except ErroValidacao:
            return None
        linhas = self._banco.consultar("SELECT * FROM clientes WHERE numero_whatsapp = ?", (numero,))
        return self._montar(linhas[0]) if linhas else None

    def obter_por_id(self, id_cliente: int) -> Cliente | None:
        linhas = self._banco.consultar("SELECT * FROM clientes WHERE id = ?", (id_cliente,))
        return self._montar(linhas[0]) if linhas else None

    def obter_ou_criar(self, numero: str, nome: str | None = None) -> Cliente:
        return self.obter(numero) or self.salvar(Cliente(numero, nome))

    def listar(self) -> list[Cliente]:
        return [self._montar(linha) for linha in self._banco.consultar("SELECT * FROM clientes ORDER BY id")]

    def excluir(self, numero: str) -> None:
        try:
            with self._banco.transacao() as con:
                cursor = con.execute(
                    "DELETE FROM clientes WHERE numero_whatsapp = ?", (Cliente.normalizar_numero(numero),)
                )
        except sqlite3.IntegrityError:
            raise ErroValidacao("Cliente possui atendimentos registrados.") from None
        if cursor.rowcount == 0:
            raise ErroRegistroNaoEncontrado(f"Cliente {numero} não encontrado.")

    @staticmethod
    def _montar(linha: sqlite3.Row) -> Cliente:
        return Cliente(linha["numero_whatsapp"], linha["nome"], id=linha["id"])


# ----------------------------------------------------------------- atendimentos
class RepositorioAtendimentos(Repositorio[Atendimento]):
    """Persistência do atendimento, mensagens, produtos consultados e recebimento."""

    STATUS_FILA = (
        StatusAtendimento.AGUARDANDO_ATENDENTE,
        StatusAtendimento.EM_ATENDIMENTO_HUMANO,
        StatusAtendimento.COMPRA_CONFIRMADA,
    )

    def __init__(
        self,
        banco: BancoDeDados,
        clientes: RepositorioClientes,
        usuarios: RepositorioUsuarios,
        produtos: RepositorioProdutos,
    ) -> None:
        super().__init__(banco)
        self._clientes = clientes
        self._usuarios = usuarios
        self._produtos = produtos

    def salvar(self, atendimento: Atendimento) -> Atendimento:
        if atendimento.cliente.id is None:
            self._clientes.salvar(atendimento.cliente)
        for produto in atendimento.produtos_consultados:
            if produto.id is None:
                raise ErroValidacao(f"Produto {produto.codigo} precisa estar salvo antes do atendimento.")
        responsavel = atendimento.responsavel
        if responsavel is not None and responsavel.id is None:
            raise ErroValidacao("O responsável precisa estar salvo antes do atendimento.")
        registro = atendimento.registro_recebimento

        dados = (
            atendimento.cliente.id,
            atendimento.inicio.isoformat(),
            atendimento.fim.isoformat() if atendimento.fim else None,
            atendimento.status.name,
            atendimento.motivo.name if atendimento.motivo else None,
            responsavel.id if responsavel else None,
            atendimento.codigo_nao_localizado,
        )
        with self._banco.transacao() as con:
            if atendimento.id is None:
                novo_id = _id_inserido(
                    con.execute(
                        "INSERT INTO atendimentos (cliente_id, inicio, fim, status, motivo, responsavel_id, "
                        "codigo_nao_localizado) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        dados,
                    )
                )
            else:
                con.execute(
                    "UPDATE atendimentos SET cliente_id = ?, inicio = ?, fim = ?, status = ?, motivo = ?, "
                    "responsavel_id = ?, codigo_nao_localizado = ? WHERE id = ?",
                    (*dados, atendimento.id),
                )
                novo_id = atendimento.id
            con.execute("DELETE FROM atendimento_produtos WHERE atendimento_id = ?", (novo_id,))
            con.executemany(
                "INSERT INTO atendimento_produtos (atendimento_id, produto_id, ordem) VALUES (?, ?, ?)",
                [(novo_id, p.id, ordem) for ordem, p in enumerate(atendimento.produtos_consultados, start=1)],
            )
            con.execute("DELETE FROM mensagens WHERE atendimento_id = ?", (novo_id,))
            con.executemany(
                "INSERT INTO mensagens (atendimento_id, autor, texto, data_hora, automatica) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (novo_id, m.autor, m.texto, m.data_hora.isoformat(), int(m.automatica))
                    for m in atendimento.mensagens
                ],
            )
            con.execute("DELETE FROM registros_recebimento WHERE atendimento_id = ?", (novo_id,))
            if registro is not None:
                if registro.atendente.id is None:
                    raise ErroValidacao("O atendente do registro precisa estar salvo.")
                con.execute(
                    "INSERT INTO registros_recebimento (atendimento_id, tipo, data_hora, atendente_id) "
                    "VALUES (?, ?, ?, ?)",
                    (novo_id, registro.tipo.name, registro.data_hora.isoformat(), registro.atendente.id),
                )
        if atendimento.id is None:
            atendimento.atribuir_id(novo_id)
        return atendimento

    def obter(self, id_atendimento: int) -> Atendimento | None:
        linhas = self._banco.consultar("SELECT * FROM atendimentos WHERE id = ?", (id_atendimento,))
        return self._montar(linhas[0]) if linhas else None

    def listar(
        self,
        status: Iterable[StatusAtendimento] | None = None,
        desde: datetime | None = None,
        ate: datetime | None = None,
    ) -> list[Atendimento]:
        """Lista em ordem de chegada, com filtros opcionais de status e período (RF17)."""
        condicoes, parametros = [], []
        if status is not None:
            status = list(status)
            condicoes.append(f"status IN ({', '.join('?' * len(status))})")
            parametros += [s.name for s in status]
        if desde is not None:
            condicoes.append("inicio >= ?")
            parametros.append(desde.isoformat())
        if ate is not None:
            condicoes.append("inicio < ?")
            parametros.append(ate.isoformat())
        sql = "SELECT * FROM atendimentos"
        if condicoes:
            sql += " WHERE " + " AND ".join(condicoes)
        sql += " ORDER BY inicio, id"
        return [self._montar(linha) for linha in self._banco.consultar(sql, tuple(parametros))]

    def listar_fila(self) -> list[Atendimento]:
        return self.listar(status=self.STATUS_FILA)

    def obter_ativo_por_cliente(self, numero: str) -> Atendimento | None:
        linhas = self._banco.consultar(
            "SELECT a.* FROM atendimentos a JOIN clientes c ON c.id = a.cliente_id "
            "WHERE c.numero_whatsapp = ? AND a.status <> ? ORDER BY a.id DESC LIMIT 1",
            (Cliente.normalizar_numero(numero), StatusAtendimento.ENCERRADO.name),
        )
        return self._montar(linhas[0]) if linhas else None

    def excluir(self, id_atendimento: int) -> None:
        with self._banco.transacao() as con:
            cursor = con.execute("DELETE FROM atendimentos WHERE id = ?", (id_atendimento,))
        if cursor.rowcount == 0:
            raise ErroRegistroNaoEncontrado(f"Atendimento {id_atendimento} não encontrado.")

    def _montar(self, linha: sqlite3.Row) -> Atendimento:
        id_atendimento = linha["id"]
        produtos = [
            _existente(self._produtos.obter_por_id(vinculo["produto_id"]), "produto")
            for vinculo in self._banco.consultar(
                "SELECT produto_id FROM atendimento_produtos WHERE atendimento_id = ? ORDER BY ordem",
                (id_atendimento,),
            )
        ]
        mensagens = [
            Mensagem(m["autor"], m["texto"], datetime.fromisoformat(m["data_hora"]), bool(m["automatica"]))
            for m in self._banco.consultar(
                "SELECT * FROM mensagens WHERE atendimento_id = ? ORDER BY id", (id_atendimento,)
            )
        ]
        registro = None
        linha_registro = self._banco.consultar(
            "SELECT * FROM registros_recebimento WHERE atendimento_id = ?", (id_atendimento,)
        )
        if linha_registro:
            r = linha_registro[0]
            registro = RegistroRecebimento(
                TipoRecebimento[r["tipo"]],
                _existente(self._usuarios.obter_por_id(r["atendente_id"]), "atendente"),
                _data(r["data_hora"]),
            )
        return Atendimento.restaurar(
            id=id_atendimento,
            cliente=_existente(self._clientes.obter_por_id(linha["cliente_id"]), "cliente"),
            inicio=datetime.fromisoformat(linha["inicio"]),
            fim=_data(linha["fim"]),
            status=StatusAtendimento[linha["status"]],
            motivo=MotivoEncaminhamento[linha["motivo"]] if linha["motivo"] else None,
            responsavel=self._usuarios.obter_por_id(linha["responsavel_id"])
            if linha["responsavel_id"]
            else None,
            registro=registro,
            produtos=produtos,
            mensagens=mensagens,
            codigo_nao_localizado=linha["codigo_nao_localizado"],
        )
