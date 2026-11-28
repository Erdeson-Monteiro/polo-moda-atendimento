"""Testes da interface de terminal com entradas simuladas (fluxos de ponta a ponta)."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from polo_moda.__main__ import main
from polo_moda.cli import InterfaceTerminal
from polo_moda.models import Atendente, StatusAtendimento, TipoRecebimento
from tests.fabricas import sistema_com_dados

CLIENTE = "99988887777"
LOGIN_ADMIN = ["2", "admin", "senha123"]
LOGIN_ATENDENTE = ["2", "atendente", "senha123"]
SAIR_DO_PAINEL_E_DO_SISTEMA = ["0", "0"]


class BaseInterface(unittest.TestCase):
    def executar(self, entradas: list[str]):
        sistema, canal, _ = sistema_com_dados()
        self.addCleanup(sistema.fechar)
        fila = iter(entradas)
        saidas: list[str] = []
        InterfaceTerminal(sistema, entrada=lambda _: next(fila), saida=saidas.append).executar()
        return sistema, canal, "\n".join(saidas)


class TestMenuPrincipal(BaseInterface):
    def test_simulacao_do_cliente(self):
        _, canal, saida = self.executar(["1", CLIENTE, "1042", "", "quero comprar", "voltar", "0"])
        self.assertIn("status: Aguardando atendente", saida)
        self.assertTrue(any("Camisa Polo Aurora" in t for t in canal.textos_para(CLIENTE)))

    def test_numero_invalido_na_simulacao(self):
        _, _, saida = self.executar(["1", "123", "0"])
        self.assertIn("Número de WhatsApp inválido", saida)

    def test_opcao_invalida(self):
        _, _, saida = self.executar(["9", "0"])
        self.assertIn("Opção inválida.", saida)

    def test_login_invalido(self):
        _, _, saida = self.executar(["2", "admin", "errada", "0"])
        self.assertIn("Login ou senha inválidos.", saida)


class TestMenuPorPerfil(BaseInterface):
    """O menu é montado a partir das permissões polimórficas do usuário."""

    def test_menu_do_atendente(self):
        _, _, saida = self.executar([*LOGIN_ATENDENTE, *SAIR_DO_PAINEL_E_DO_SISTEMA])
        self.assertIn("Fila de atendimentos", saida)
        self.assertIn("Alterar disponibilidade", saida)
        self.assertNotIn("Cadastrar produto", saida)
        self.assertNotIn("Cadastrar usuário", saida)

    def test_menu_do_gestor(self):
        _, _, saida = self.executar(["2", "gestor", "senha123", *SAIR_DO_PAINEL_E_DO_SISTEMA])
        self.assertIn("Consultar registros de atendimento", saida)
        self.assertNotIn("Fila de atendimentos", saida)

    def test_opcao_inexistente_no_painel(self):
        _, _, saida = self.executar([*LOGIN_ATENDENTE, "99", *SAIR_DO_PAINEL_E_DO_SISTEMA])
        self.assertIn("Opção inválida.", saida)


class TestFluxoDoAtendente(BaseInterface):
    def test_atendimento_completo_pelo_painel(self):
        entradas = [
            *["1", CLIENTE, "1042", "quero comprar", "voltar"],
            *LOGIN_ATENDENTE,
            "4",  # fila
            *["5", "1"],  # assumir
            *["6", "#1"],  # histórico
            *["7", "1", "Aceitamos PIX."],  # responder
            *["8", "1"],  # confirmar pagamento
            *["9", "1", "2"],  # registrar entrega pela loja
            *["1", ""],  # listar produtos
            *["2", "1042"],  # prévia
            *["3", "1042", "M", "Azul", "3"],  # variação indisponível
            *["11", "99955554444", "1043", "Cliente ligou"],  # registro manual (#2)
            *["10", "2"],  # encerrar #2
            *["5", "abc"],  # número inválido
            *SAIR_DO_PAINEL_E_DO_SISTEMA,
        ]
        sistema, canal, saida = self.executar(entradas)

        self.assertIn("Assumido: #1", saida)
        self.assertIn("Histórico (", saida)
        self.assertIn("Mensagem enviada.", saida)
        self.assertIn("Status: Compra confirmada", saida)
        self.assertIn("Registrado: Entrega pela loja", saida)
        self.assertIn("[1043] Bermuda Sarja", saida)
        self.assertIn("[imagem] polo.jpg", saida)
        self.assertIn("Erro: Informe um número de atendimento válido.", saida)
        self.assertIn("Aceitamos PIX.", canal.textos_para(CLIENTE))

        compra = sistema.repo_atendimentos.obter(1)
        manual = sistema.repo_atendimentos.obter(2)
        assert compra is not None and manual is not None
        self.assertIs(compra.registro_recebimento.tipo, TipoRecebimento.ENTREGA_LOJA)
        self.assertIs(manual.status, StatusAtendimento.ENCERRADO)
        variacao = sistema.catalogo.obter("1042").obter_variacao("M", "Azul")
        self.assertEqual(variacao.disponibilidade.rotulo, "Indisponível")

    def test_resposta_com_whatsapp_fora_do_ar(self):
        sistema, canal, _ = sistema_com_dados()
        self.addCleanup(sistema.fechar)
        sistema.atendimento.receber_mensagem(CLIENTE, "atendente")
        atendente = sistema.repo_usuarios.obter("atendente")
        assert atendente is not None
        sistema.atendimento.assumir(atendente, 1)
        canal.disponivel = False
        fila = iter([*LOGIN_ATENDENTE, "7", "1", "Oi", *SAIR_DO_PAINEL_E_DO_SISTEMA])
        saidas: list[str] = []
        InterfaceTerminal(sistema, entrada=lambda _: next(fila), saida=saidas.append).executar()
        self.assertIn("WhatsApp indisponível", "\n".join(saidas))


class TestFluxoDoAdministrador(BaseInterface):
    def test_cadastrar_produto(self):
        entradas = [
            *LOGIN_ADMIN,
            "4",  # cadastrar produto
            *["2000", "Camiseta Teste", "49,90", "", "1"],  # código, nome, preço, descrição, disponibilidade
            *["camiseta.jpg", ""],  # imagens
            *["M", "Preta", ""],  # variações
            "s",  # publicar
            *SAIR_DO_PAINEL_E_DO_SISTEMA,
        ]
        sistema, _, saida = self.executar(entradas)
        self.assertIn("Produto cadastrado: [2000] Camiseta Teste – R$ 49,90", saida)
        self.assertTrue(sistema.catalogo.consultar_por_codigo("2000").publicado)

    def test_manutencao_do_catalogo_registros_e_usuarios(self):
        entradas = [
            *LOGIN_ADMIN,
            *["5", "1042", "Polo Aurora Slim", "", "99,90"],  # editar
            *["6", "1042", "polo-costas.png"],  # imagem
            *["7", "1042", "G", "Preta"],  # variação
            *["8", "1043", "2"],  # despublicar
            *["8", "1043", "1"],  # publicar
            *["9", "1043"],  # excluir
            *["18", "01/11/2026", "30/11/2026", "s", "5"],  # registros encerrados no período
            *["18", "31/02/2026"],  # data inválida
            "19",  # listar usuários
            *["20", "2", "Dora", "dora", "senha456"],  # cadastrar atendente
            *SAIR_DO_PAINEL_E_DO_SISTEMA,
        ]
        sistema, _, saida = self.executar(entradas)
        produto = sistema.catalogo.obter("1042")
        self.assertEqual(produto.nome, "Polo Aurora Slim")
        self.assertEqual(str(produto.preco), "99.90")
        self.assertEqual(len(produto.imagens), 2)
        self.assertIn("G", produto.tamanhos)
        self.assertIn("Produto 1043 excluído.", saida)
        self.assertIn("0 registro(s):", saida)
        self.assertIn("Erro: Data inválida: use dd/mm/aaaa.", saida)
        self.assertIn("admin", saida)
        self.assertIsInstance(sistema.repo_usuarios.obter("dora"), Atendente)

    def test_erro_de_negocio_e_exibido_sem_encerrar(self):
        _, _, saida = self.executar([*LOGIN_ADMIN, "2", "9999", *SAIR_DO_PAINEL_E_DO_SISTEMA])
        self.assertIn("Erro: Produto 9999 não encontrado.", saida)
        self.assertIn("Até logo!", saida)


class TestPontoDeEntrada(unittest.TestCase):
    """``python -m polo_moda``: carga inicial automática e encerramento limpo."""

    def test_banco_novo_recebe_carga_inicial(self):
        with tempfile.TemporaryDirectory() as pasta:
            saida = io.StringIO()
            with patch("builtins.input", side_effect=["0"]), redirect_stdout(saida):
                main(["--banco", str(Path(pasta) / "app.db")])
        self.assertIn("carga inicial com 3 usuários e 5 produtos", saida.getvalue())
        self.assertIn("Até logo!", saida.getvalue())

    def test_fim_da_entrada_encerra_sem_erro(self):
        with tempfile.TemporaryDirectory() as pasta:
            saida = io.StringIO()
            with patch("builtins.input", side_effect=EOFError), redirect_stdout(saida):
                main(["--banco", str(Path(pasta) / "app.db")])
        self.assertIn("Aplicação encerrada.", saida.getvalue())


if __name__ == "__main__":
    unittest.main()
