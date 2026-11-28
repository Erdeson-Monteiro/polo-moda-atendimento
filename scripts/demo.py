"""Demonstração não interativa do fluxo completo (útil na validação técnica).

Uso: python scripts/demo.py
Usa um banco em memória; nada é gravado em disco.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from polo_moda.exceptions import ErroCanalIndisponivel, ErroSistema
from polo_moda.models import Disponibilidade, TipoRecebimento
from polo_moda.persistence.carga_inicial import carregar_dados_iniciais
from polo_moda.services import CanalConsole
from polo_moda.sistema import Sistema

CLIENTE = "99 98888-7777"


class CanalDemonstracao(CanalConsole):
    """Canal de console que pode simular a queda do WhatsApp (RN10)."""

    def __init__(self) -> None:
        super().__init__()
        self.disponivel = True

    def enviar_texto(self, numero: str, texto: str) -> None:
        self._verificar_disponibilidade()
        super().enviar_texto(numero, texto)

    def enviar_imagem(self, numero: str, arquivo: str, legenda: str = "") -> None:
        self._verificar_disponibilidade()
        super().enviar_imagem(numero, arquivo, legenda)

    def _verificar_disponibilidade(self) -> None:
        if not self.disponivel:
            raise ErroCanalIndisponivel("WhatsApp fora do ar")


def etapa(titulo: str) -> None:
    print(f"\n{'=' * 70}\n{titulo}\n{'=' * 70}")


def cliente_diz(sistema: Sistema, texto: str, numero: str = CLIENTE) -> None:
    print(f"\nCliente: {texto}")
    atendimento = sistema.atendimento.receber_mensagem(numero, texto)
    motivo = f" – motivo: {atendimento.motivo.rotulo}" if atendimento.motivo else ""
    print(f"  (atendimento #{atendimento.id}: {atendimento.status.rotulo}{motivo})")


def main() -> None:
    canal = CanalDemonstracao()
    with Sistema(canal=canal) as sistema:
        carregar_dados_iniciais(sistema.repo_usuarios, sistema.repo_produtos)
        autenticar = sistema.autenticacao.autenticar
        admin = autenticar("admin", "admin123").usuario_autenticado()
        atendente = autenticar("atendente", "atende123").usuario_autenticado()
        gestor = autenticar("gestor", "gestor123").usuario_autenticado()

        etapa("UC01 – Cliente consulta produto por código (RF08–RF13)")
        cliente_diz(sistema, "Oi, tenho interesse no produto 1042")

        etapa("UC01 A1 – Código não localizado (RN05)")
        cliente_diz(sistema, "E o 9999?")

        etapa("UC05 – Atendente marca variação como indisponível (RF06, RN07)")
        sistema.catalogo.alterar_disponibilidade(
            atendente, "1042", Disponibilidade.INDISPONIVEL, "M", "Azul-marinho"
        )
        print("Atendente alterou M/Azul-marinho para Indisponível.")
        try:
            sistema.catalogo.editar_produto(atendente, "1042", preco="99,90")
        except ErroSistema as erro:
            print(f"Atendente tentou alterar o preço → bloqueado: {erro}")
        cliente_diz(sistema, "1042")  # a consulta seguinte reflete a alteração (RN04)

        etapa("UC02 A1 – Intenção de compra encaminha para a fila (RN12, RN13)")
        cliente_diz(sistema, "Quero comprar")

        etapa("UC03 – Atendente assume a conversa")
        fila = sistema.atendimento.listar_fila(atendente)
        for item in fila:
            print(f"  Fila: {item}")
        id_atendimento = fila[0].id
        assert id_atendimento is not None  # atendimentos da fila já estão gravados
        sistema.atendimento.assumir(atendente, id_atendimento)

        etapa("UC04 – Pagamento confirmado e forma de recebimento (RF16, RN08)")
        try:
            sistema.atendimento.registrar_recebimento(atendente, id_atendimento, TipoRecebimento.ENTREGA_LOJA)
        except ErroSistema as erro:
            print(f"Antes da confirmação do pagamento → bloqueado: {erro}")
        sistema.atendimento.confirmar_pagamento(atendente, id_atendimento)
        atendimento = sistema.atendimento.registrar_recebimento(
            atendente, id_atendimento, TipoRecebimento.ENTREGA_LOJA
        )
        print(f"Registro: {atendimento.registro_recebimento}")

        etapa("RN10 – Falha do WhatsApp aciona contingência manual")
        canal.disponivel = False
        cliente_diz(sistema, "1043", numero="99 97777-1234")
        canal.disponivel = True

        etapa("UC07 – Gestor consulta registros (RF17, RN09)")
        for registro in sistema.registros.filtrar(gestor):
            print(f"  {registro}")
        print(f"  Totais: {sistema.registros.contagem_por_status(gestor)}")

        etapa("Métodos especiais")
        produto = sistema.catalogo.obter("1042")
        atendimento = sistema.atendimento.obter(admin, id_atendimento)
        print(f"str(produto)     = {produto}")
        print(f"repr(produto)    = {produto!r}")
        print(f"len(atendimento) = {len(atendimento)} mensagens no histórico")
        print(f"admin == admin recarregado do banco? {admin == sistema.repo_usuarios.obter('admin')}")


if __name__ == "__main__":
    main()
