"""Testes do ServicoCatalogo (RF01–RF08, RF15, RN01, RN02, RN04, RN07, UC05, UC06)."""

import unittest

from polo_moda.exceptions import (
    ErroCodigoDuplicado,
    ErroPermissaoNegada,
    ErroProdutoNaoEncontrado,
    ErroProdutoReferenciado,
    ErroValidacao,
)
from polo_moda.models import Atendimento, Disponibilidade, Produto
from tests.fabricas import cliente, novo_produto, sistema_com_dados


class TestCatalogo(unittest.TestCase):
    def setUp(self):
        self.sistema, self.canal, u = sistema_com_dados()
        self.admin, self.atendente, self.gestor = u["admin"], u["atendente"], u["gestor"]
        self.catalogo = self.sistema.catalogo

    def tearDown(self):
        self.sistema.fechar()

    # ---------------------------------------------------------------- RF01
    def test_administrador_cadastra_e_publica(self):
        produto = self.catalogo.cadastrar_produto(self.admin, novo_produto("2001", publicar=False))
        self.assertIsNotNone(produto.id)
        self.assertTrue(self.catalogo.consultar_por_codigo("2001").publicado)

    def test_cadastro_sem_publicar(self):
        self.catalogo.cadastrar_produto(self.admin, novo_produto("2001", publicar=False), publicar=False)
        with self.assertRaises(ErroProdutoNaoEncontrado):
            self.catalogo.consultar_por_codigo("2001")

    def test_codigo_duplicado_e_rejeitado_rf07(self):
        with self.assertRaises(ErroCodigoDuplicado):
            self.catalogo.cadastrar_produto(self.admin, novo_produto("1042"))

    def test_codigo_de_produto_despublicado_continua_reservado(self):
        self.catalogo.despublicar(self.admin, "1042")
        with self.assertRaises(ErroCodigoDuplicado):
            self.catalogo.cadastrar_produto(self.admin, novo_produto("1042"))

    def test_publicar_sem_imagem_e_impedido_uc06_a2(self):
        with self.assertRaises(ErroValidacao):
            self.catalogo.cadastrar_produto(self.admin, Produto("2002", "Sem foto", 10))
        self.assertIsNone(self.sistema.repo_produtos.obter("2002"))

    def test_atendente_e_gestor_nao_cadastram_rn07(self):
        for usuario in (self.atendente, self.gestor):
            with self.subTest(perfil=usuario.perfil), self.assertRaises(ErroPermissaoNegada):
                self.catalogo.cadastrar_produto(usuario, novo_produto("3000"))

    # ---------------------------------------------------------- RF02 / RF04
    def test_edicao_reflete_na_consulta_seguinte_rn04(self):
        self.catalogo.editar_produto(self.admin, "1042", preco="99,90", nome="Polo Aurora Slim")
        produto = self.catalogo.consultar_por_codigo("1042")
        self.assertEqual(str(produto.preco), "99.90")
        self.assertEqual(produto.nome, "Polo Aurora Slim")

    def test_atendente_nao_altera_preco_uc05_a1(self):
        with self.assertRaises(ErroPermissaoNegada):
            self.catalogo.editar_produto(self.atendente, "1042", preco="1,00")
        self.assertEqual(str(self.catalogo.obter("1042").preco), "129.90")

    def test_edicao_com_preco_invalido_nao_grava(self):
        with self.assertRaises(ErroValidacao):
            self.catalogo.editar_produto(self.admin, "1042", preco="-1")
        self.assertEqual(str(self.catalogo.obter("1042").preco), "129.90")

    # -------------------------------------------------------- RF03 / RF05
    def test_imagens_e_variacoes_restritas_ao_administrador(self):
        self.catalogo.adicionar_imagem(self.admin, "1042", "polo-costas.jpg")
        self.catalogo.adicionar_variacao(self.admin, "1042", "G", "Azul")
        produto = self.catalogo.obter("1042")
        self.assertEqual(len(produto.imagens), 2)
        self.assertIn("G", produto.tamanhos)
        with self.assertRaises(ErroPermissaoNegada):
            self.catalogo.adicionar_imagem(self.atendente, "1042", "outra.jpg")
        with self.assertRaises(ErroPermissaoNegada):
            self.catalogo.adicionar_variacao(self.atendente, "1042", "GG", "Azul")

    def test_remover_imagem_e_variacao(self):
        self.catalogo.adicionar_imagem(self.admin, "1042", "extra.jpg")
        self.catalogo.remover_imagem(self.admin, "1042", "polo.jpg")
        self.catalogo.remover_variacao(self.admin, "1042", "M", "Azul")
        produto = self.catalogo.obter("1042")
        self.assertEqual([i.arquivo for i in produto.imagens], ["extra.jpg"])
        self.assertEqual(produto.variacoes, ())

    # ---------------------------------------------------------------- RF06
    def test_atendente_altera_disponibilidade_do_produto(self):
        self.catalogo.alterar_disponibilidade(self.atendente, "1042", "Indisponível")
        self.assertIs(
            self.catalogo.consultar_por_codigo("1042").disponibilidade_atual, Disponibilidade.INDISPONIVEL
        )

    def test_atendente_altera_disponibilidade_da_variacao(self):
        self.catalogo.alterar_disponibilidade(
            self.atendente, "1042", Disponibilidade.BAIXO_ESTOQUE, "M", "Azul"
        )
        variacao = self.catalogo.obter("1042").obter_variacao("M", "Azul")
        self.assertIs(variacao.disponibilidade, Disponibilidade.BAIXO_ESTOQUE)

    def test_variacao_exige_tamanho_e_cor(self):
        with self.assertRaises(ErroValidacao):
            self.catalogo.alterar_disponibilidade(self.admin, "1042", Disponibilidade.DISPONIVEL, tamanho="M")

    def test_gestor_nao_altera_disponibilidade(self):
        with self.assertRaises(ErroPermissaoNegada):
            self.catalogo.alterar_disponibilidade(self.gestor, "1042", Disponibilidade.INDISPONIVEL)

    # ---------------------------------------------------------- RF08 / RN02
    def test_consulta_por_codigo_valida_formato(self):
        for codigo in ("", "abc#", "9999", None):
            with self.subTest(codigo=codigo), self.assertRaises(ErroProdutoNaoEncontrado):
                self.catalogo.consultar_por_codigo(codigo)

    def test_produto_despublicado_nao_e_consultavel(self):
        self.catalogo.despublicar(self.admin, "1042")
        with self.assertRaises(ErroProdutoNaoEncontrado):
            self.catalogo.consultar_por_codigo("1042")
        self.catalogo.publicar(self.admin, "1042")
        self.assertEqual(self.catalogo.consultar_por_codigo("1042").codigo, "1042")

    # ---------------------------------------------------------------- RF15
    def test_buscar_por_nome_codigo_e_filtros(self):
        self.assertEqual([p.codigo for p in self.catalogo.buscar(self.admin, "bermuda")], ["1043"])
        self.assertEqual([p.codigo for p in self.catalogo.buscar(self.atendente, "1042")], ["1042"])
        self.assertEqual(len(self.catalogo.buscar(self.admin)), 2)
        self.catalogo.alterar_disponibilidade(self.admin, "1043", Disponibilidade.INDISPONIVEL)
        self.assertEqual(
            [p.codigo for p in self.catalogo.buscar(self.admin, disponibilidade="INDISPONIVEL")], ["1043"]
        )
        self.catalogo.despublicar(self.admin, "1042")
        self.assertEqual([p.codigo for p in self.catalogo.buscar(self.admin, publicado=False)], ["1042"])

    def test_busca_ignora_acentos(self):
        self.catalogo.editar_produto(self.admin, "1043", nome="Calção Praia")
        self.assertEqual(len(self.catalogo.buscar(self.admin, "calcao")), 1)

    def test_gestor_nao_acessa_catalogo(self):
        with self.assertRaises(ErroPermissaoNegada):
            self.catalogo.buscar(self.gestor)

    def test_previa_da_mensagem_uc06(self):
        previa = self.catalogo.pre_visualizar(self.admin, "1042")
        self.assertIn("Camisa Polo Aurora", previa[0])
        self.assertEqual(previa[1], "[imagem] polo.jpg")

    # ---------------------------------------------------------- exclusão
    def test_excluir_produto_sem_referencias(self):
        self.catalogo.excluir_produto(self.admin, "1043")
        with self.assertRaises(ErroProdutoNaoEncontrado):
            self.catalogo.obter("1043")

    def test_produto_consultado_nao_pode_ser_excluido_rf07(self):
        atendimento = Atendimento(cliente())
        atendimento.registrar_consulta(self.catalogo.obter("1042"))
        self.sistema.repo_atendimentos.salvar(atendimento)
        with self.assertRaises(ErroProdutoReferenciado):
            self.catalogo.excluir_produto(self.admin, "1042")


if __name__ == "__main__":
    unittest.main()
