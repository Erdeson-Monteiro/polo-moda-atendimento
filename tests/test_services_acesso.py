"""Testes de autenticação, usuários e registros (RF17, RF18, UC07, UC08, RN09, RNF03)."""

import unittest
from datetime import date, timedelta

from polo_moda.exceptions import (
    ErroCredenciaisInvalidas,
    ErroPermissaoNegada,
    ErroRegistroNaoEncontrado,
    ErroSessaoExpirada,
    ErroValidacao,
)
from polo_moda.models import Atendente, Perfil, TipoRecebimento
from polo_moda.models import StatusAtendimento as S
from tests.fabricas import RelogioFalso, sistema_com_dados


class TestAutenticacao(unittest.TestCase):
    def setUp(self):
        self.relogio = RelogioFalso()
        self.sistema, _, self.usuarios = sistema_com_dados(self.relogio)
        self.auth = self.sistema.autenticacao

    def tearDown(self):
        self.sistema.fechar()

    def test_login_valido_inicia_sessao_com_perfil(self):
        sessao = self.auth.autenticar("atendente", "senha123")
        self.assertTrue(sessao.ativa)
        self.assertIsInstance(sessao.usuario_autenticado(), Atendente)
        self.assertTrue(sessao.token)

    def test_mensagem_de_erro_nao_revela_dado_incorreto_uc08(self):
        mensagens = []
        for login, senha in (("atendente", "errada"), ("inexistente", "senha123"), ("", "")):
            with self.assertRaises(ErroCredenciaisInvalidas) as contexto:
                self.auth.autenticar(login, senha)
            mensagens.append(str(contexto.exception))
        self.assertEqual(set(mensagens), {"Login ou senha inválidos."})

    def test_usuario_inativo_nao_autentica(self):
        self.sistema.usuarios.alterar_ativo(self.usuarios["admin"], "gestor", False)
        with self.assertRaises(ErroCredenciaisInvalidas):
            self.auth.autenticar("gestor", "senha123")

    def test_sessao_expira_por_inatividade_rnf03(self):
        sessao = self.auth.autenticar("admin", "senha123")
        self.relogio.avancar(minutes=14)
        self.assertEqual(sessao.usuario_autenticado().login, "admin")  # uso renova a sessão
        self.relogio.avancar(minutes=14)
        self.assertTrue(sessao.ativa)
        self.relogio.avancar(minutes=16)
        self.assertFalse(sessao.ativa)
        with self.assertRaises(ErroSessaoExpirada):
            _ = sessao.usuario_autenticado()

    def test_logout(self):
        sessao = self.auth.autenticar("admin", "senha123")
        sessao.encerrar()
        with self.assertRaises(ErroSessaoExpirada):
            _ = sessao.usuario_autenticado()


class TestUsuarios(unittest.TestCase):
    def setUp(self):
        self.sistema, _, u = sistema_com_dados()
        self.admin, self.atendente = u["admin"], u["atendente"]
        self.servico = self.sistema.usuarios

    def tearDown(self):
        self.sistema.fechar()

    def test_administrador_cadastra_usuario_com_perfil_rf18(self):
        novo = self.servico.cadastrar(self.admin, Perfil.ATENDENTE, "Dora", "dora", "senha456")
        self.assertIsInstance(novo, Atendente)
        self.assertTrue(self.sistema.repo_usuarios.obter("dora").verificar_senha("senha456"))

    def test_login_duplicado(self):
        with self.assertRaises(ErroValidacao):
            self.servico.cadastrar(self.admin, "GESTOR", "Outro", "atendente", "senha456")

    def test_apenas_administrador_gerencia_usuarios(self):
        with self.assertRaises(ErroPermissaoNegada):
            self.servico.cadastrar(self.atendente, "ATENDENTE", "X", "xyz", "senha456")
        with self.assertRaises(ErroPermissaoNegada):
            self.servico.listar(self.atendente)

    def test_listar_e_desativar(self):
        self.assertEqual(len(self.servico.listar(self.admin)), 3)
        self.assertFalse(self.servico.alterar_ativo(self.admin, "atendente", False).ativo)
        with self.assertRaises(ErroValidacao):
            self.servico.alterar_ativo(self.admin, "admin", False)
        with self.assertRaises(ErroRegistroNaoEncontrado):
            self.servico.alterar_ativo(self.admin, "ninguem", False)


class TestRegistros(unittest.TestCase):
    """UC07 – Consultar registros de atendimento."""

    def setUp(self):
        self.relogio = RelogioFalso()
        self.sistema, _, u = sistema_com_dados(self.relogio)
        self.admin, self.atendente, self.gestor = u["admin"], u["atendente"], u["gestor"]
        at = self.sistema.atendimento
        # Dia 20: compra concluída
        at.receber_mensagem("99911110001", "1042")
        compra = at.receber_mensagem("99911110001", "quero comprar")
        at.assumir(self.atendente, compra.id)
        at.confirmar_pagamento(self.atendente, compra.id)
        at.registrar_recebimento(self.atendente, compra.id, TipoRecebimento.ENTREGA_LOJA)
        # Dia 22: cliente aguardando atendente
        self.relogio.avancar(days=2)
        at.receber_mensagem("99911110002", "atendente")

    def tearDown(self):
        self.sistema.fechar()

    def test_registro_contem_dados_do_rf17(self):
        registro = self.sistema.registros.filtrar(self.gestor)[0]
        self.assertEqual(registro.produtos, ("1042",))
        self.assertEqual(registro.motivo, "compra ou pagamento")
        self.assertEqual(registro.status, "Encerrado")
        self.assertEqual(registro.forma_recebimento, "Entrega pela loja")
        self.assertEqual(registro.responsavel, "Beto Atendente")

    def test_numero_do_cliente_e_mascarado_rn09(self):
        for registro in self.sistema.registros.filtrar(self.gestor):
            self.assertTrue(registro.cliente.startswith("*******"))
            self.assertNotIn("9991111", str(registro))

    def test_filtro_por_periodo(self):
        dia20 = date(2026, 11, 20)
        self.assertEqual(len(self.sistema.registros.filtrar(self.gestor, dia20, dia20)), 1)
        self.assertEqual(len(self.sistema.registros.filtrar(self.gestor, dia20 + timedelta(days=1))), 1)
        self.assertEqual(len(self.sistema.registros.filtrar(self.gestor, fim=date(2026, 11, 19))), 0)

    def test_filtro_por_status(self):
        registros = self.sistema.registros.filtrar(self.gestor, status=S.AGUARDANDO_ATENDENTE)
        self.assertEqual([r.status for r in registros], ["Aguardando atendente"])
        self.assertEqual(
            len(self.sistema.registros.filtrar(self.admin, status=["ENCERRADO", "AGUARDANDO_ATENDENTE"])), 2
        )

    def test_periodo_invalido(self):
        with self.assertRaises(ErroValidacao):
            self.sistema.registros.filtrar(self.gestor, date(2026, 11, 22), date(2026, 11, 20))

    def test_atendente_nao_consulta_registros(self):
        with self.assertRaises(ErroPermissaoNegada):
            self.sistema.registros.filtrar(self.atendente)

    def test_contagem_por_status(self):
        contagem = self.sistema.registros.contagem_por_status(self.gestor)
        self.assertEqual(contagem["Encerrado"], 1)
        self.assertEqual(contagem["Aguardando atendente"], 1)
        self.assertEqual(contagem["Compra confirmada"], 0)


if __name__ == "__main__":
    unittest.main()
