"""Testes da persistência SQLite (CRUD, composição, associações e carga inicial)."""

import json
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from polo_moda.exceptions import (
    ErroCodigoDuplicado,
    ErroProdutoReferenciado,
    ErroRegistroNaoEncontrado,
    ErroValidacao,
)
from polo_moda.models import (
    Atendimento,
    Cliente,
    Disponibilidade,
    MotivoEncaminhamento,
    Produto,
    TipoRecebimento,
)
from polo_moda.models import (
    StatusAtendimento as S,
)
from polo_moda.persistence import BancoDeDados
from polo_moda.persistence.carga_inicial import ARQUIVO_PADRAO, carregar_dados_iniciais
from polo_moda.sistema import Sistema
from tests.fabricas import admin, atendente, cliente, gestor, novo_produto


class BasePersistencia(unittest.TestCase):
    def setUp(self):
        self.sistema = Sistema(":memory:")
        self.usuarios = self.sistema.repo_usuarios
        self.produtos = self.sistema.repo_produtos
        self.clientes = self.sistema.repo_clientes
        self.atendimentos = self.sistema.repo_atendimentos

    def tearDown(self):
        self.sistema.fechar()


class TestBancoDeDados(unittest.TestCase):
    def test_cria_todas_as_tabelas(self):
        with BancoDeDados() as banco:
            banco.criar_estrutura()
            banco.criar_estrutura()  # idempotente
            tabelas = {
                linha["name"]
                for linha in banco.consultar("SELECT name FROM sqlite_master WHERE type = 'table'")
            }
        esperadas = {
            "usuarios",
            "produtos",
            "variacoes",
            "imagens",
            "clientes",
            "atendimentos",
            "atendimento_produtos",
            "mensagens",
            "registros_recebimento",
        }
        self.assertTrue(esperadas <= tabelas)

    def test_transacao_desfaz_em_caso_de_erro(self):
        with BancoDeDados() as banco:
            banco.criar_estrutura()
            with self.assertRaises(sqlite3.IntegrityError), banco.transacao() as con:
                con.execute("INSERT INTO clientes (numero_whatsapp) VALUES ('99988887777')")
                con.execute("INSERT INTO clientes (numero_whatsapp) VALUES ('99988887777')")
            self.assertEqual(banco.consultar("SELECT COUNT(*) AS n FROM clientes")[0]["n"], 0)

    def test_context_manager_fecha_conexao(self):
        banco = BancoDeDados()
        with banco:
            banco.criar_estrutura()
        self.assertIsNone(banco._conexao)
        self.assertEqual(repr(banco), "BancoDeDados(caminho=':memory:')")


class TestRepositorioUsuarios(BasePersistencia):
    def test_salvar_e_recuperar_preserva_subclasse_e_senha(self):
        self.usuarios.salvar(atendente())
        recuperado = self.usuarios.obter("ATENDENTE")
        self.assertEqual(type(recuperado).__name__, "Atendente")
        self.assertTrue(recuperado.verificar_senha("senha123"))

    def test_atualizar_e_excluir(self):
        usuario = self.usuarios.salvar(gestor())
        usuario.nome = "Gestora Nova"
        self.usuarios.salvar(usuario)
        self.assertEqual(self.usuarios.obter("gestor").nome, "Gestora Nova")
        self.assertEqual(len(self.usuarios), 1)
        self.usuarios.excluir("gestor")
        self.assertNotIn("gestor", self.usuarios)
        with self.assertRaises(ErroRegistroNaoEncontrado):
            self.usuarios.excluir("gestor")

    def test_login_unico(self):
        self.usuarios.salvar(admin())
        with self.assertRaises(ErroValidacao):
            self.usuarios.salvar(admin())


class TestRepositorioProdutos(BasePersistencia):
    def test_salvar_e_recuperar_com_composicao(self):
        produto = novo_produto(imagens=("b.jpg", "a.jpg"), variacoes=(("M", "Azul"), ("G", "Preta")))
        produto.obter_variacao("G", "Preta").disponibilidade = Disponibilidade.BAIXO_ESTOQUE
        self.produtos.salvar(produto)
        recuperado = self.produtos.obter("1042")
        self.assertEqual(recuperado, produto)
        self.assertEqual(recuperado.preco, produto.preco)
        self.assertTrue(recuperado.publicado)
        self.assertEqual([i.arquivo for i in recuperado.imagens], ["b.jpg", "a.jpg"])
        self.assertIs(recuperado.obter_variacao("G", "Preta").disponibilidade, Disponibilidade.BAIXO_ESTOQUE)

    def test_atualizacao_substitui_componentes(self):
        produto = self.produtos.salvar(novo_produto(variacoes=(("M", "Azul"), ("G", "Azul"))))
        produto.remover_variacao("G", "Azul")
        produto.adicionar_imagem("nova.png")
        self.produtos.salvar(produto)
        recuperado = self.produtos.obter("1042")
        self.assertEqual(len(recuperado.variacoes), 1)
        self.assertEqual(len(recuperado.imagens), 2)

    def test_excluir_produto_remove_componentes_em_cascata(self):
        self.produtos.salvar(novo_produto())
        self.produtos.excluir("1042")
        banco = self.sistema.banco
        self.assertEqual(banco.consultar("SELECT COUNT(*) AS n FROM variacoes")[0]["n"], 0)
        self.assertEqual(banco.consultar("SELECT COUNT(*) AS n FROM imagens")[0]["n"], 0)

    def test_codigo_duplicado_no_banco(self):
        self.produtos.salvar(novo_produto("1042"))
        with self.assertRaises(ErroCodigoDuplicado):
            self.produtos.salvar(novo_produto("1042"))

    def test_listar_apenas_publicados(self):
        self.produtos.salvar(novo_produto("1"))
        self.produtos.salvar(novo_produto("2", publicar=False))
        self.assertEqual([p.codigo for p in self.produtos.listar()], ["1", "2"])
        self.assertEqual([p.codigo for p in self.produtos.listar(apenas_publicados=True)], ["1"])

    def test_obter_codigo_invalido_ou_inexistente(self):
        self.assertIsNone(self.produtos.obter("###"))
        self.assertIsNone(self.produtos.obter("5555"))
        with self.assertRaises(ErroRegistroNaoEncontrado):
            self.produtos.excluir("5555")


class TestRepositorioClientes(BasePersistencia):
    def test_obter_ou_criar_nao_duplica(self):
        a = self.clientes.obter_ou_criar("(99) 98888-7777")
        b = self.clientes.obter_ou_criar("99988887777")
        self.assertEqual(a.id, b.id)
        self.assertEqual(len(self.clientes), 1)

    def test_atualizar_nome_e_excluir(self):
        c = self.clientes.salvar(Cliente("99988887777"))
        c.nome = "João"
        self.clientes.salvar(c)
        self.assertEqual(self.clientes.obter("99988887777").nome, "João")
        self.clientes.excluir("99988887777")
        self.assertIsNone(self.clientes.obter("99988887777"))

    def test_cliente_com_atendimento_nao_pode_ser_excluido(self):
        self.atendimentos.salvar(Atendimento(cliente()))
        with self.assertRaises(ErroValidacao):
            self.clientes.excluir("99988887777")


class TestRepositorioAtendimentos(BasePersistencia):
    def montar_atendimento_completo(self):
        usuario = self.usuarios.salvar(atendente())
        produto = self.produtos.salvar(novo_produto())
        at = Atendimento(cliente(), inicio=datetime(2026, 11, 20, 10, 0))
        at.registrar_mensagem("cliente", "1042", data_hora=datetime(2026, 11, 20, 10, 0))
        at.registrar_mensagem(
            "sistema", "bloco do produto", automatica=True, data_hora=datetime(2026, 11, 20, 10, 0, 1)
        )
        at.registrar_consulta(produto)
        at.encaminhar(MotivoEncaminhamento.COMPRA_PAGAMENTO)
        at.assumir(usuario)
        at.confirmar_pagamento(usuario)
        at.registrar_recebimento(TipoRecebimento.ENTREGA_LOJA, usuario, datetime(2026, 11, 20, 11, 0))
        return self.atendimentos.salvar(at)

    def test_salvar_e_recuperar_grafo_completo(self):
        original = self.montar_atendimento_completo()
        recuperado = self.atendimentos.obter(original.id)
        self.assertEqual(recuperado, original)
        self.assertIs(recuperado.status, S.ENCERRADO)
        self.assertIs(recuperado.motivo, MotivoEncaminhamento.COMPRA_PAGAMENTO)
        self.assertEqual(recuperado.cliente, original.cliente)
        self.assertEqual(recuperado.responsavel.login, "atendente")
        self.assertEqual(recuperado.produto_relacionado.codigo, "1042")
        self.assertEqual(len(recuperado), 2)
        self.assertTrue(recuperado.mensagens[1].automatica)
        self.assertIs(recuperado.registro_recebimento.tipo, TipoRecebimento.ENTREGA_LOJA)
        self.assertEqual(recuperado.fim, datetime(2026, 11, 20, 11, 0))

    def test_excluir_atendimento_remove_composicao_em_cascata(self):
        at = self.montar_atendimento_completo()
        self.atendimentos.excluir(at.id)
        banco = self.sistema.banco
        for tabela in ("mensagens", "registros_recebimento", "atendimento_produtos"):
            with self.subTest(tabela=tabela):
                self.assertEqual(banco.consultar(f"SELECT COUNT(*) AS n FROM {tabela}")[0]["n"], 0)
        self.assertIsNotNone(self.produtos.obter("1042"))  # associação: produto continua existindo
        with self.assertRaises(ErroRegistroNaoEncontrado):
            self.atendimentos.excluir(at.id)

    def test_produto_referenciado_nao_e_excluido(self):
        self.montar_atendimento_completo()
        with self.assertRaises(ErroProdutoReferenciado):
            self.produtos.excluir("1042")

    def test_obter_ativo_por_cliente(self):
        encerrado = Atendimento(cliente())
        encerrado.encerrar()
        self.atendimentos.salvar(encerrado)
        self.assertIsNone(self.atendimentos.obter_ativo_por_cliente("99988887777"))
        ativo = self.atendimentos.salvar(Atendimento(cliente()))
        self.assertEqual(self.atendimentos.obter_ativo_por_cliente("99988887777").id, ativo.id)

    def test_produto_nao_salvo_e_rejeitado(self):
        at = Atendimento(cliente())
        at.registrar_consulta(Produto("9", "Não salvo", 10))
        with self.assertRaises(ErroValidacao):
            self.atendimentos.salvar(at)


class TestPersistenciaEmArquivo(unittest.TestCase):
    """Os dados permanecem disponíveis após encerrar a aplicação."""

    def test_dados_sobrevivem_ao_fechamento(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "sub" / "teste.db"
            with Sistema(caminho) as sistema:
                usuario = sistema.repo_usuarios.salvar(admin())
                sistema.catalogo.cadastrar_produto(usuario, novo_produto("7777", publicar=False))
                sistema.atendimento.receber_mensagem("99988887777", "7777")
            with Sistema(caminho) as reaberto:
                self.assertEqual(reaberto.catalogo.consultar_por_codigo("7777").nome, "Camisa Polo Aurora")
                self.assertEqual(len(reaberto.repo_atendimentos), 1)
                self.assertTrue(reaberto.autenticacao.autenticar("admin", "senha123").ativa)


class TestCargaInicial(unittest.TestCase):
    def test_carga_do_arquivo_padrao(self):
        with Sistema() as sistema:
            inseridos = carregar_dados_iniciais(sistema.repo_usuarios, sistema.repo_produtos)
            dados = json.loads(ARQUIVO_PADRAO.read_text(encoding="utf-8"))
            self.assertEqual(
                inseridos, {"usuarios": len(dados["usuarios"]), "produtos": len(dados["produtos"])}
            )
            self.assertEqual(sistema.catalogo.consultar_por_codigo("1042").nome, "Camisa Polo Aurora")
            self.assertFalse(sistema.repo_produtos.obter("1046").publicado)

    def test_carga_e_idempotente(self):
        with Sistema() as sistema:
            carregar_dados_iniciais(sistema.repo_usuarios, sistema.repo_produtos)
            self.assertEqual(
                carregar_dados_iniciais(sistema.repo_usuarios, sistema.repo_produtos),
                {"usuarios": 0, "produtos": 0},
            )


if __name__ == "__main__":
    unittest.main()
