"""Testes do atendimento automatizado e da fila (RF09–RF14, RF16, RF17, RN03–RN06, RN10–RN13)."""

import unittest

from polo_moda.exceptions import (
    ErroAtendimentoJaAssumido,
    ErroPagamentoNaoConfirmado,
    ErroPermissaoNegada,
    ErroRegistroNaoEncontrado,
)
from polo_moda.models import Disponibilidade, MotivoEncaminhamento, Necessidade, TipoRecebimento
from polo_moda.models import StatusAtendimento as S
from polo_moda.services import ClassificadorNecessidade, FormatadorResposta
from tests.fabricas import NUMERO, RelogioFalso, sistema_com_dados

PREFIXO = FormatadorResposta.PREFIXO


class BaseAtendimento(unittest.TestCase):
    def setUp(self):
        self.relogio = RelogioFalso()
        self.sistema, self.canal, u = sistema_com_dados(self.relogio)
        self.admin, self.atendente, self.gestor = u["admin"], u["atendente"], u["gestor"]
        self.servico = self.sistema.atendimento

    def tearDown(self):
        self.sistema.fechar()

    def cliente_diz(self, texto, numero=NUMERO):
        self.relogio.avancar(seconds=10)
        return self.servico.receber_mensagem(numero, texto)

    def textos(self):
        return self.canal.textos_para("99988887777")

    def levar_para_fila(self):
        self.cliente_diz("Tenho interesse no produto 1042")
        return self.cliente_diz("Quero comprar")


class TestConsultaAutomatica(BaseAtendimento):
    """UC01 – Consultar produto por código."""

    def test_primeira_mensagem_cria_atendimento_e_responde_automaticamente_rf09(self):
        atendimento = self.cliente_diz("Tenho interesse no produto 1042")
        self.assertIsNotNone(atendimento.id)
        self.assertIs(atendimento.status, S.ATENDIMENTO_AUTOMATICO)
        self.assertTrue(all(t.startswith(PREFIXO) for t in self.textos()))
        self.assertIn("atendimento automático", self.textos()[0])

    def test_envia_bloco_unico_fotos_e_opcoes_rf11_rf12(self):
        self.cliente_diz("1042")
        bloco = self.textos()[1]
        for trecho in (
            "Camisa Polo Aurora",
            "R$ 129,90",
            "Tamanhos: M",
            "Cores: Azul",
            "Disponibilidade: Disponível",
        ):
            self.assertIn(trecho, bloco)
        imagens = [m for m in self.canal.enviadas if m.tipo == "imagem"]
        self.assertEqual([m.conteudo for m in imagens], ["polo.jpg"])
        self.assertIn("2 - Falar com atendente", self.textos()[-1])  # RN06

    def test_consulta_registra_produto_no_atendimento_rf17(self):
        atendimento = self.cliente_diz("1042")
        self.cliente_diz("e o 1043?")
        atendimento = self.sistema.repo_atendimentos.obter(atendimento.id)
        self.assertEqual([p.codigo for p in atendimento.produtos_consultados], ["1042", "1043"])

    def test_mensagens_do_mesmo_cliente_ficam_no_mesmo_atendimento(self):
        primeiro = self.cliente_diz("1042")
        segundo = self.cliente_diz("1043")
        self.assertEqual(primeiro.id, segundo.id)
        self.assertGreater(len(segundo), len(primeiro))

    def test_codigo_nao_localizado_rn05(self):
        atendimento = self.cliente_diz("produto 9999")
        self.assertIn("Não localizamos o código 9999", self.textos()[-1])
        self.assertIn("2 para falar com um atendente", self.textos()[-1])
        self.assertIs(atendimento.status, S.ATENDIMENTO_AUTOMATICO)
        self.assertEqual(atendimento.codigo_nao_localizado, "9999")

    def test_produto_indisponivel_sem_promessa_de_reserva_rn03_rf13(self):
        self.sistema.catalogo.alterar_disponibilidade(self.atendente, "1042", Disponibilidade.INDISPONIVEL)
        self.cliente_diz("1042")
        bloco = self.textos()[1]
        self.assertIn("Disponibilidade: Indisponível", bloco)
        self.assertIn("Não realizamos reserva", bloco)

    def test_resposta_usa_dados_atuais_do_catalogo_rn04(self):
        self.cliente_diz("1042")
        self.sistema.catalogo.editar_produto(self.admin, "1042", preco="99,90")
        self.cliente_diz("1042")
        self.assertIn("R$ 99,90", self.textos()[-2])

    def test_opcao_1_pede_novo_codigo(self):
        self.cliente_diz("1042")
        self.cliente_diz("1")
        self.assertIn("Envie o código do produto", self.textos()[-1])

    def test_saudacao_sem_codigo_mostra_opcoes(self):
        atendimento = self.cliente_diz("Boa tarde!")
        self.assertIs(atendimento.status, S.ATENDIMENTO_AUTOMATICO)
        self.assertIn("1 - Enviar outro código", self.textos()[-1])

    def test_cliente_encerra_conversa(self):
        self.cliente_diz("1042")
        atendimento = self.cliente_diz("obrigado, tchau")
        self.assertIs(atendimento.status, S.ENCERRADO)
        novo = self.cliente_diz("1043")
        self.assertNotEqual(novo.id, atendimento.id)


class TestEncaminhamento(BaseAtendimento):
    """UC02 – Solicitar atendimento humano (RF10, RF14, RN06, RN12, RN13)."""

    def test_pedido_de_atendente_em_qualquer_etapa(self):
        atendimento = self.cliente_diz("Quero falar com um atendente")
        self.assertIs(atendimento.status, S.AGUARDANDO_ATENDENTE)
        self.assertIs(atendimento.motivo, MotivoEncaminhamento.SOLICITACAO_CLIENTE)
        self.assertIn("transferir você para um atendente", self.textos()[-1])  # RN12

    def test_opcao_2_do_menu(self):
        self.cliente_diz("1042")
        atendimento = self.cliente_diz("2")
        self.assertIs(atendimento.status, S.AGUARDANDO_ATENDENTE)
        self.assertEqual(atendimento.produto_relacionado.codigo, "1042")

    def test_intencao_de_compra_rn13(self):
        atendimento = self.levar_para_fila()
        self.assertIs(atendimento.motivo, MotivoEncaminhamento.COMPRA_PAGAMENTO)
        self.assertIn("concluir a compra", self.textos()[-1])

    def test_compra_com_codigo_registra_produto(self):
        atendimento = self.cliente_diz("Quero comprar o 1043")
        self.assertEqual(atendimento.produto_relacionado.codigo, "1043")
        self.assertIs(atendimento.status, S.AGUARDANDO_ATENDENTE)

    def test_atendente_apos_codigo_nao_localizado(self):
        self.cliente_diz("9999")
        atendimento = self.cliente_diz("atendente")
        self.assertIs(atendimento.motivo, MotivoEncaminhamento.CODIGO_NAO_LOCALIZADO)

    def test_duvida_fora_do_catalogo(self):
        self.cliente_diz("1042")
        atendimento = self.cliente_diz("Vocês fazem ajuste na barra da calça?")
        self.assertIs(atendimento.motivo, MotivoEncaminhamento.DUVIDA_NAO_ATENDIDA)

    def test_cliente_na_fila_recebe_aviso_e_nao_reinicia_atendimento(self):
        primeiro = self.levar_para_fila()
        segundo = self.cliente_diz("1043")
        self.assertEqual(primeiro.id, segundo.id)
        self.assertIs(segundo.status, S.AGUARDANDO_ATENDENTE)
        self.assertIn("já está na fila", self.textos()[-1])

    def test_mensagem_em_atendimento_humano_fica_no_historico(self):
        atendimento = self.levar_para_fila()
        self.servico.assumir(self.atendente, atendimento.id)
        enviados_antes = len(self.canal.enviadas)
        atendimento = self.cliente_diz("Pode ser no PIX?")
        self.assertEqual(len(self.canal.enviadas), enviados_antes)  # sem resposta automática
        self.assertEqual(atendimento.mensagens[-1].texto, "Pode ser no PIX?")
        self.assertIs(atendimento.status, S.EM_ATENDIMENTO_HUMANO)


class TestFilaHumana(BaseAtendimento):
    """UC03 e UC04."""

    def test_fila_ordenada_por_chegada(self):
        self.cliente_diz("atendente", numero="99911110001")
        self.cliente_diz("atendente", numero="99911110002")
        fila = self.servico.listar_fila(self.atendente)
        self.assertEqual([a.cliente.numero_whatsapp for a in fila], ["99911110001", "99911110002"])

    def test_atendimento_automatico_nao_aparece_na_fila(self):
        self.cliente_diz("1042")
        self.assertEqual(self.servico.listar_fila(self.atendente), [])

    def test_gestor_nao_ve_fila(self):
        with self.assertRaises(ErroPermissaoNegada):
            self.servico.listar_fila(self.gestor)

    def test_assumir_e_notificar_cliente(self):
        atendimento = self.servico.assumir(self.atendente, self.levar_para_fila().id)
        self.assertIs(atendimento.status, S.EM_ATENDIMENTO_HUMANO)
        self.assertEqual(atendimento.responsavel, self.atendente)
        self.assertIn("Beto Atendente", self.textos()[-1])

    def test_conversa_ja_assumida_por_outro_atendente_uc03_a1(self):
        id_atendimento = self.levar_para_fila().id
        self.servico.assumir(self.atendente, id_atendimento)
        with self.assertRaises(ErroAtendimentoJaAssumido):
            self.servico.assumir(self.admin, id_atendimento)

    def test_somente_responsavel_responde(self):
        id_atendimento = self.levar_para_fila().id
        self.servico.assumir(self.atendente, id_atendimento)
        self.assertTrue(self.servico.responder_cliente(self.atendente, id_atendimento, "Aceitamos PIX."))
        self.assertEqual(self.textos()[-1], "Aceitamos PIX.")
        with self.assertRaises(ErroPermissaoNegada):
            self.servico.responder_cliente(self.admin, id_atendimento, "Oi")

    def test_fluxo_de_compra_e_recebimento_uc04(self):
        id_atendimento = self.levar_para_fila().id
        self.servico.assumir(self.atendente, id_atendimento)
        with self.assertRaises(ErroPagamentoNaoConfirmado):  # RN08
            self.servico.registrar_recebimento(self.atendente, id_atendimento, TipoRecebimento.RETIRADA_LOJA)
        self.servico.confirmar_pagamento(self.atendente, id_atendimento)
        atendimento = self.servico.registrar_recebimento(self.atendente, id_atendimento, "Retirada na loja")
        self.assertIs(atendimento.status, S.ENCERRADO)
        salvo = self.sistema.repo_atendimentos.obter(id_atendimento)
        self.assertIs(salvo.registro_recebimento.tipo, TipoRecebimento.RETIRADA_LOJA)
        self.assertEqual(salvo.registro_recebimento.atendente, self.atendente)
        self.assertIn("Compra registrada", self.textos()[-1])

    def test_encerrar_sem_compra(self):
        id_atendimento = self.levar_para_fila().id
        self.servico.assumir(self.atendente, id_atendimento)
        self.assertIs(self.servico.encerrar(self.atendente, id_atendimento).status, S.ENCERRADO)

    def test_atendimento_inexistente(self):
        with self.assertRaises(ErroRegistroNaoEncontrado):
            self.servico.assumir(self.atendente, 999)


class TestContingencia(BaseAtendimento):
    """RN10 – falhas externas não impedem o atendimento manual."""

    def test_falha_no_whatsapp_encaminha_para_fila(self):
        self.canal.disponivel = False
        atendimento = self.cliente_diz("1042")
        self.assertIs(atendimento.status, S.AGUARDANDO_ATENDENTE)
        self.assertIs(atendimento.motivo, MotivoEncaminhamento.FALHA_INTEGRACAO)
        self.assertIn("Falha no envio", atendimento.mensagens[-1].texto)
        self.assertEqual(len(self.servico.listar_fila(self.atendente)), 1)

    def test_resposta_do_atendente_com_canal_fora_fica_registrada(self):
        id_atendimento = self.levar_para_fila().id
        self.servico.assumir(self.atendente, id_atendimento)
        self.canal.disponivel = False
        self.assertFalse(
            self.servico.responder_cliente(self.atendente, id_atendimento, "Seu pedido está pronto")
        )
        salvo = self.sistema.repo_atendimentos.obter(id_atendimento)
        self.assertIn("Seu pedido está pronto", [m.texto for m in salvo.mensagens])

    def test_registro_de_recebimento_com_canal_fora(self):
        id_atendimento = self.levar_para_fila().id
        self.servico.assumir(self.atendente, id_atendimento)
        self.servico.confirmar_pagamento(self.atendente, id_atendimento)
        self.canal.disponivel = False
        atendimento = self.servico.registrar_recebimento(
            self.atendente, id_atendimento, TipoRecebimento.ENTREGA_LOJA
        )
        self.assertIs(atendimento.status, S.ENCERRADO)

    def test_registro_manual_de_atendimento(self):
        atendimento = self.servico.registrar_atendimento_manual(
            self.atendente, "99955554444", ["1042", "1043"], "Cliente ligou na loja"
        )
        self.assertIs(atendimento.status, S.EM_ATENDIMENTO_HUMANO)
        self.assertIs(atendimento.motivo, MotivoEncaminhamento.REGISTRO_MANUAL)
        self.assertEqual(atendimento.responsavel, self.atendente)
        self.assertEqual([p.codigo for p in atendimento.produtos_consultados], ["1042", "1043"])

    def test_registro_manual_assume_atendimento_que_estava_na_fila(self):
        self.canal.disponivel = False
        na_fila = self.cliente_diz("1042")
        atendimento = self.servico.registrar_atendimento_manual(
            self.atendente, NUMERO, observacao="Atendido por telefone"
        )
        self.assertEqual(atendimento.id, na_fila.id)
        self.assertIs(atendimento.status, S.EM_ATENDIMENTO_HUMANO)

    def test_gestor_nao_registra_manual(self):
        with self.assertRaises(ErroPermissaoNegada):
            self.servico.registrar_atendimento_manual(self.gestor, NUMERO)


class TestInatividade(BaseAtendimento):
    def test_encerra_conversas_automaticas_inativas(self):
        self.cliente_diz("1042")
        self.cliente_diz("atendente", numero="99911110001")  # na fila: não é encerrado
        self.relogio.avancar(minutes=31)
        self.assertEqual(self.servico.encerrar_inativos(), 1)
        self.assertEqual(len(self.servico.listar_fila(self.atendente)), 1)

    def test_conversa_recente_nao_e_encerrada(self):
        self.cliente_diz("1042")
        self.relogio.avancar(minutes=5)
        self.assertEqual(self.servico.encerrar_inativos(), 0)


class TestClassificador(unittest.TestCase):
    """RF10 – identificação da necessidade."""

    def setUp(self):
        self.classificador = ClassificadorNecessidade()

    def test_casos(self):
        casos = {
            "Tenho interesse no produto 1042": (Necessidade.CONSULTAR_PRODUTO, "1042"),
            "cp-10": (Necessidade.CONSULTAR_PRODUTO, "CP-10"),
            "1": (Necessidade.CONSULTAR_PRODUTO, None),
            "2": (Necessidade.FALAR_ATENDENTE, None),
            "Quero falar com uma PESSOA": (Necessidade.FALAR_ATENDENTE, None),
            "3": (Necessidade.COMPRAR, None),
            "Quero comprar o 1043": (Necessidade.COMPRAR, "1043"),
            "Como faço o pagamento?": (Necessidade.COMPRAR, None),
            "Obrigado!": (Necessidade.ENCERRAR, None),
            "Bom dia": (Necessidade.DESCONHECIDA, None),
            "": (Necessidade.DESCONHECIDA, None),
        }
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(self.classificador.classificar(texto), esperado)

    def test_ignora_acentos(self):
        self.assertEqual(
            self.classificador.classificar("Quero falar com alguém")[0], Necessidade.FALAR_ATENDENTE
        )


if __name__ == "__main__":
    unittest.main()
