"""Testes de Produto, Variacao e Imagem (RF01–RF07, RN01, RN03)."""

import unittest
from decimal import Decimal

from polo_moda.exceptions import ErroValidacao
from polo_moda.models import Disponibilidade, Imagem, Produto, Variacao
from tests.fabricas import novo_produto


class TestCriacaoProduto(unittest.TestCase):
    def test_cria_produto_com_dados_minimos(self):
        produto = Produto("1042", "Camisa Polo Aurora", "129.90")
        self.assertEqual(produto.codigo, "1042")
        self.assertEqual(produto.preco, Decimal("129.90"))
        self.assertIs(produto.disponibilidade, Disponibilidade.DISPONIVEL)
        self.assertFalse(produto.publicado)
        self.assertIsNone(produto.id)

    def test_codigo_e_normalizado_para_maiusculas(self):
        self.assertEqual(Produto(" cp-10 ", "Camisa", 10).codigo, "CP-10")

    def test_codigo_invalido_e_rejeitado(self):
        for codigo in ("", "   ", "12 34", "ABC#1", "X" * 21, None):
            with self.subTest(codigo=codigo), self.assertRaises(ErroValidacao):
                Produto(codigo, "Camisa", 10)

    def test_codigo_nao_pode_ser_alterado(self):
        produto = Produto("1042", "Camisa", 10)
        with self.assertRaises(AttributeError):
            produto.codigo = "2000"

    def test_nome_obrigatorio_e_limitado(self):
        with self.assertRaises(ErroValidacao):
            Produto("1", "   ", 10)
        with self.assertRaises(ErroValidacao):
            Produto("1", "x" * 101, 10)

    def test_preco_aceita_formato_brasileiro(self):
        self.assertEqual(Produto("1", "Camisa", "1.234,56").preco, Decimal("1234.56"))
        self.assertEqual(Produto("1", "Camisa", "R$ 89,90").preco, Decimal("89.90"))

    def test_preco_deve_ser_positivo(self):
        for preco in (0, -5, "abc", "NaN", None):
            with self.subTest(preco=preco), self.assertRaises(ErroValidacao):
                Produto("1", "Camisa", preco)

    def test_preco_formatado(self):
        self.assertEqual(Produto("1", "Jaqueta", "1289.5").preco_formatado, "R$ 1.289,50")

    def test_alterar_preco_valida_novo_valor(self):
        produto = Produto("1", "Camisa", 10)
        produto.preco = "15,00"
        self.assertEqual(produto.preco, Decimal("15.00"))
        with self.assertRaises(ErroValidacao):
            produto.preco = 0
        self.assertEqual(produto.preco, Decimal("15.00"))

    def test_disponibilidade_aceita_nome_ou_rotulo(self):
        produto = Produto("1", "Camisa", 10, disponibilidade="baixo estoque")
        self.assertIs(produto.disponibilidade, Disponibilidade.BAIXO_ESTOQUE)
        produto.disponibilidade = "INDISPONIVEL"
        self.assertIs(produto.disponibilidade, Disponibilidade.INDISPONIVEL)
        with self.assertRaises(ErroValidacao):
            produto.disponibilidade = "esgotadíssimo"


class TestPublicacaoEImagens(unittest.TestCase):
    def test_publicar_exige_ao_menos_uma_imagem(self):
        produto = Produto("1", "Camisa", 10)
        with self.assertRaises(ErroValidacao):
            produto.publicar()
        produto.adicionar_imagem("foto.jpg")
        produto.publicar()
        self.assertTrue(produto.publicado)

    def test_despublicar(self):
        produto = novo_produto()
        produto.despublicar()
        self.assertFalse(produto.publicado)

    def test_imagens_sao_ordenadas_pela_ordem_de_exibicao(self):
        produto = Produto("1", "Camisa", 10)
        produto.adicionar_imagem("b.jpg", 2)
        produto.adicionar_imagem("a.png", 1)
        produto.adicionar_imagem("c.webp")  # ordem automática = 3
        self.assertEqual([i.arquivo for i in produto.imagens], ["a.png", "b.jpg", "c.webp"])

    def test_imagem_duplicada_e_rejeitada(self):
        produto = novo_produto(imagens=("foto.jpg",))
        with self.assertRaises(ErroValidacao):
            produto.adicionar_imagem("foto.jpg")

    def test_formato_de_imagem_invalido(self):
        with self.assertRaises(ErroValidacao):
            Imagem("documento.pdf")
        with self.assertRaises(ErroValidacao):
            Imagem("foto.jpg", 0)

    def test_produto_publicado_nao_pode_ficar_sem_imagem(self):
        produto = novo_produto(imagens=("foto.jpg",))
        with self.assertRaises(ErroValidacao):
            produto.remover_imagem("foto.jpg")
        produto.despublicar()
        produto.remover_imagem("foto.jpg")
        self.assertEqual(produto.imagens, ())

    def test_colecoes_sao_expostas_como_tuplas(self):
        produto = novo_produto()
        self.assertIsInstance(produto.imagens, tuple)
        self.assertIsInstance(produto.variacoes, tuple)


class TestVariacoes(unittest.TestCase):
    def test_adicionar_variacao_normaliza_dados(self):
        variacao = Produto("1", "Camisa", 10).adicionar_variacao(" m ", "azul-marinho")
        self.assertEqual((variacao.tamanho, variacao.cor), ("M", "Azul-marinho"))

    def test_variacao_duplicada_e_rejeitada(self):
        produto = Produto("1", "Camisa", 10)
        produto.adicionar_variacao("M", "Azul")
        with self.assertRaises(ErroValidacao):
            produto.adicionar_variacao("m", "AZUL")

    def test_tamanhos_e_cores_sem_repeticao(self):
        produto = Produto("1", "Camisa", 10)
        for tamanho, cor in (("P", "Azul"), ("M", "Azul"), ("M", "Branca")):
            produto.adicionar_variacao(tamanho, cor)
        self.assertEqual(produto.tamanhos, ["P", "M"])
        self.assertEqual(produto.cores, ["Azul", "Branca"])

    def test_obter_e_remover_variacao(self):
        produto = novo_produto(variacoes=(("M", "Azul"), ("G", "Azul")))
        self.assertEqual(produto.obter_variacao("g", "azul").tamanho, "G")
        produto.remover_variacao("G", "Azul")
        self.assertEqual(len(produto.variacoes), 1)
        with self.assertRaises(ErroValidacao):
            produto.obter_variacao("GG", "Azul")

    def test_variacao_invalida(self):
        with self.assertRaises(ErroValidacao):
            Variacao("", "Azul")
        with self.assertRaises(ErroValidacao):
            Variacao("M", "")


class TestDisponibilidadeAtual(unittest.TestCase):
    """RN03: somente produtos disponíveis são apresentados como disponíveis."""

    def test_produto_indisponivel_prevalece(self):
        produto = novo_produto()
        produto.disponibilidade = Disponibilidade.INDISPONIVEL
        self.assertIs(produto.disponibilidade_atual, Disponibilidade.INDISPONIVEL)
        self.assertFalse(produto.esta_disponivel)

    def test_todas_variacoes_indisponiveis_tornam_produto_indisponivel(self):
        produto = novo_produto(variacoes=(("M", "Azul"), ("G", "Azul")))
        for variacao in produto.variacoes:
            variacao.disponibilidade = Disponibilidade.INDISPONIVEL
        self.assertIs(produto.disponibilidade_atual, Disponibilidade.INDISPONIVEL)

    def test_uma_variacao_disponivel_mantem_produto_disponivel(self):
        produto = novo_produto(variacoes=(("M", "Azul"), ("G", "Azul")))
        produto.obter_variacao("M", "Azul").disponibilidade = Disponibilidade.INDISPONIVEL
        self.assertTrue(produto.esta_disponivel)


class TestMetodosEspeciaisProduto(unittest.TestCase):
    def test_eq_compara_pelo_codigo(self):
        self.assertEqual(Produto("1042", "A", 10), Produto("1042", "B", 20))
        self.assertNotEqual(Produto("1042", "A", 10), Produto("1043", "A", 10))
        self.assertNotEqual(Produto("1042", "A", 10), "1042")

    def test_hash_permite_uso_em_conjuntos(self):
        self.assertEqual(len({Produto("1", "A", 10), Produto("1", "B", 10)}), 1)

    def test_str_e_repr(self):
        produto = Produto("1042", "Camisa Polo Aurora", "129.90")
        self.assertEqual(str(produto), "[1042] Camisa Polo Aurora – R$ 129,90 (Disponível)")
        self.assertEqual(
            repr(produto), "Produto(codigo='1042', nome='Camisa Polo Aurora', preco=Decimal('129.90'))"
        )

    def test_variacao_eq_ignora_disponibilidade_e_str(self):
        a = Variacao("M", "Azul", Disponibilidade.DISPONIVEL)
        b = Variacao("m", "azul", Disponibilidade.INDISPONIVEL)
        self.assertEqual(a, b)
        self.assertEqual(str(b), "M / Azul – Indisponível")

    def test_imagem_lt_permite_ordenacao(self):
        self.assertLess(Imagem("b.jpg", 1), Imagem("a.jpg", 2))


class TestIdentidadeImutavel(unittest.TestCase):
    """Atributos usados em ``__eq__``/``__hash__`` são somente leitura."""

    def test_tamanho_e_cor_da_variacao_sao_somente_leitura(self):
        variacao = Variacao("M", "Azul")
        with self.assertRaises(AttributeError):
            variacao.tamanho = "G"  # type: ignore[misc]
        with self.assertRaises(AttributeError):
            variacao.cor = "Preta"  # type: ignore[misc]

    def test_arquivo_da_imagem_e_somente_leitura(self):
        with self.assertRaises(AttributeError):
            Imagem("a.jpg").arquivo = "b.jpg"  # type: ignore[misc]

    def test_hash_permanece_estavel_ao_alterar_disponibilidade(self):
        variacao = Variacao("M", "Azul")
        conjunto = {variacao}
        variacao.disponibilidade = Disponibilidade.INDISPONIVEL
        self.assertIn(variacao, conjunto)


if __name__ == "__main__":
    unittest.main()
