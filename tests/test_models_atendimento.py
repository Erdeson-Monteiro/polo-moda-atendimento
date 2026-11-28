"""Testes do Atendimento e da máquina de estados da Figura 9 (RF14, RF16, RN08)."""

import unittest
from datetime import datetime

from polo_moda.exceptions import (
    ErroAtendimentoJaAssumido,
    ErroPagamentoNaoConfirmado,
    ErroPermissaoNegada,
    ErroTransicaoInvalida,
    ErroValidacao,
)
from polo_moda.models import (
    Atendimento,
    Mensagem,
    MotivoEncaminhamento,
    RegistroRecebimento,
    TipoRecebimento,
)
from polo_moda.models import (
    StatusAtendimento as S,
)
from tests.fabricas import admin, atendente, cliente, gestor, novo_produto


def atendimento_na_fila(motivo=MotivoEncaminhamento.SOLICITACAO_CLIENTE):
    at = Atendimento(cliente())
    at.encaminhar(motivo)
    return at


class TestCriacao(unittest.TestCase):
    def test_estado_inicial(self):
        at = Atendimento(cliente(), inicio=datetime(2026, 11, 20, 9, 0))
        self.assertIs(at.status, S.ATENDIMENTO_AUTOMATICO)
        self.assertTrue(at.esta_ativo)
        self.assertIsNone(at.responsavel)
        self.assertIsNone(at.registro_recebimento)
        self.assertEqual(at.inicio, datetime(2026, 11, 20, 9, 0))

    def test_exige_cliente(self):
        with self.assertRaises(ErroValidacao):
            Atendimento("99988887777")


class TestTransicoes(unittest.TestCase):
    def test_fluxo_completo_com_compra(self):
        at = atendimento_na_fila(MotivoEncaminhamento.COMPRA_PAGAMENTO)
        self.assertIs(at.status, S.AGUARDANDO_ATENDENTE)
        self.assertIs(at.motivo, MotivoEncaminhamento.COMPRA_PAGAMENTO)
        usuario = atendente()
        at.assumir(usuario)
        self.assertIs(at.status, S.EM_ATENDIMENTO_HUMANO)
        self.assertEqual(at.responsavel, usuario)
        at.confirmar_pagamento(usuario)
        self.assertIs(at.status, S.COMPRA_CONFIRMADA)
        registro = at.registrar_recebimento(
            TipoRecebimento.RETIRADA_LOJA, usuario, datetime(2026, 11, 20, 11, 0)
        )
        self.assertIs(at.status, S.ENCERRADO)
        self.assertIsInstance(registro, RegistroRecebimento)
        self.assertEqual(at.fim, datetime(2026, 11, 20, 11, 0))
        self.assertIs(at.registro_recebimento.tipo, TipoRecebimento.RETIRADA_LOJA)

    def test_encerrar_consulta_automatica(self):
        at = Atendimento(cliente())
        at.encerrar()
        self.assertIs(at.status, S.ENCERRADO)
        self.assertIsNotNone(at.fim)

    def test_encerrar_sem_compra_em_atendimento_humano(self):
        at = atendimento_na_fila()
        at.assumir(atendente())
        at.encerrar()
        self.assertIs(at.status, S.ENCERRADO)

    def test_recebimento_sem_pagamento_confirmado_rn08(self):
        at = atendimento_na_fila()
        at.assumir(atendente())
        with self.assertRaises(ErroPagamentoNaoConfirmado):
            at.registrar_recebimento(TipoRecebimento.ENTREGA_LOJA, atendente())
        self.assertIsNone(at.registro_recebimento)

    def test_compra_confirmada_so_encerra_com_recebimento(self):
        at = atendimento_na_fila()
        at.assumir(atendente())
        at.confirmar_pagamento(atendente())
        with self.assertRaises(ErroTransicaoInvalida):
            at.encerrar()

    def test_transicoes_nao_previstas(self):
        casos = [
            ("assumir sem estar na fila", lambda at: at.assumir(atendente())),
            ("confirmar pagamento em atendimento automático", lambda at: at.confirmar_pagamento(atendente())),
        ]
        for descricao, operacao in casos:
            with self.subTest(descricao), self.assertRaises(ErroTransicaoInvalida):
                operacao(Atendimento(cliente()))

    def test_nao_encaminha_duas_vezes(self):
        at = atendimento_na_fila()
        with self.assertRaises(ErroTransicaoInvalida):
            at.encaminhar(MotivoEncaminhamento.COMPRA_PAGAMENTO)

    def test_aguardando_nao_pode_ser_encerrado_diretamente(self):
        with self.assertRaises(ErroTransicaoInvalida):
            atendimento_na_fila().encerrar()

    def test_encerrado_e_estado_final(self):
        at = Atendimento(cliente())
        at.encerrar()
        with self.assertRaises(ErroTransicaoInvalida):
            at.encaminhar(MotivoEncaminhamento.SOLICITACAO_CLIENTE)
        with self.assertRaises(ErroTransicaoInvalida):
            at.registrar_mensagem("cliente", "oi")


class TestAssumir(unittest.TestCase):
    def test_conversa_ja_assumida_uc03_a1(self):
        at = atendimento_na_fila()
        at.assumir(atendente("beto"))
        with self.assertRaises(ErroAtendimentoJaAssumido):
            at.assumir(atendente("carla"))

    def test_gestor_nao_assume(self):
        with self.assertRaises(ErroPermissaoNegada):
            atendimento_na_fila().assumir(gestor())

    def test_administrador_pode_assumir(self):
        at = atendimento_na_fila()
        at.assumir(admin())
        self.assertIs(at.status, S.EM_ATENDIMENTO_HUMANO)

    def test_gestor_nao_registra_recebimento(self):
        at = atendimento_na_fila()
        at.assumir(atendente())
        at.confirmar_pagamento(atendente())
        with self.assertRaises(ErroPermissaoNegada):
            at.registrar_recebimento(TipoRecebimento.RETIRADA_LOJA, gestor())


class TestAssociacoes(unittest.TestCase):
    def test_registrar_consulta_e_produto_relacionado(self):
        at = Atendimento(cliente())
        polo, bermuda = novo_produto("1042"), novo_produto("1043")
        at.registrar_consulta(polo)
        at.registrar_consulta(bermuda)
        at.registrar_consulta(polo)  # nova consulta move para o fim, sem duplicar
        self.assertEqual(at.produtos_consultados, (bermuda, polo))
        self.assertEqual(at.produto_relacionado, polo)

    def test_consulta_limpa_codigo_nao_localizado(self):
        at = Atendimento(cliente())
        at.registrar_codigo_nao_localizado("9999")
        self.assertEqual(at.codigo_nao_localizado, "9999")
        at.registrar_consulta(novo_produto())
        self.assertIsNone(at.codigo_nao_localizado)

    def test_registrar_consulta_exige_produto(self):
        with self.assertRaises(ErroValidacao):
            Atendimento(cliente()).registrar_consulta("1042")

    def test_cliente_compartilhado_entre_atendimentos(self):
        c = cliente()
        self.assertIs(Atendimento(c).cliente, Atendimento(c).cliente)


class TestMensagensEMetodosEspeciais(unittest.TestCase):
    def test_len_conta_mensagens(self):
        at = Atendimento(cliente())
        self.assertEqual(len(at), 0)
        at.registrar_mensagem("cliente", "1042")
        at.registrar_mensagem("sistema", "resposta", automatica=True)
        self.assertEqual(len(at), 2)
        self.assertTrue(at.mensagens[1].automatica)

    def test_mensagem_vazia_e_rejeitada(self):
        with self.assertRaises(ErroValidacao):
            Atendimento(cliente()).registrar_mensagem("cliente", "   ")
        with self.assertRaises(ErroValidacao):
            Mensagem("", "texto")

    def test_atendimento_nao_e_hashavel(self):
        """Entidade mutável cujo id surge na persistência não pode ser chave de set/dict."""
        with self.assertRaises(TypeError):
            hash(Atendimento(cliente(), id=1))

    def test_tabela_de_transicoes_e_imutavel(self):
        with self.assertRaises(TypeError):
            Atendimento.TRANSICOES[S.ENCERRADO] = frozenset({S.ATENDIMENTO_AUTOMATICO})  # type: ignore[index]

    def test_eq_por_id(self):
        a, b = Atendimento(cliente(), id=1), Atendimento(cliente(), id=1)
        self.assertEqual(a, b)
        self.assertNotEqual(Atendimento(cliente()), Atendimento(cliente()))

    def test_str_resume_a_fila(self):
        at = atendimento_na_fila(MotivoEncaminhamento.COMPRA_PAGAMENTO)
        at.registrar_consulta(novo_produto("1042"))
        at.atribuir_id(7)
        self.assertEqual(
            str(at), "#7 *******7777 | produto 1042 | motivo: compra ou pagamento | Aguardando atendente"
        )
        self.assertIn("AGUARDANDO_ATENDENTE", repr(at))

    def test_registro_recebimento_str(self):
        registro = RegistroRecebimento("Entrega pela loja", atendente(), datetime(2026, 11, 20, 15, 30))
        self.assertEqual(str(registro), "Entrega pela loja em 20/11/2026 15:30 por Beto Atendente")


if __name__ == "__main__":
    unittest.main()
