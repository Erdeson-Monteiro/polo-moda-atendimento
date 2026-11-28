"""Atendimento automatizado no WhatsApp e fila humana (RF09–RF14, RF16, RF17).

Realiza os casos de uso UC01 (consultar produto), UC02 (solicitar atendente),
UC03 (assumir conversa) e UC04 (registrar forma de recebimento), seguindo o
fluxo da Figura 8.
"""

from collections.abc import Callable, Iterable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta

from polo_moda.exceptions import (
    ErroCanalIndisponivel,
    ErroPermissaoNegada,
    ErroProdutoNaoEncontrado,
    ErroRegistroNaoEncontrado,
)
from polo_moda.models import Atendimento, MotivoEncaminhamento, Necessidade, StatusAtendimento, Usuario
from polo_moda.persistence.repositorios import RepositorioAtendimentos, RepositorioClientes
from polo_moda.services.canal import CanalMensagem
from polo_moda.services.catalogo import ServicoCatalogo
from polo_moda.services.classificador import ClassificadorNecessidade
from polo_moda.services.formatador import FormatadorResposta

AUTOR_CLIENTE = "cliente"
AUTOR_SISTEMA = "sistema"


@dataclass(frozen=True, slots=True)
class _Resposta:
    """Mensagem a ser enviada ao cliente: texto ou imagem com legenda."""

    texto: str = ""
    imagem: str | None = None
    legenda: str = ""


class ServicoAtendimento:
    """Coordena o atendimento automático, a fila humana e a contingência manual."""

    def __init__(
        self,
        atendimentos: RepositorioAtendimentos,
        clientes: RepositorioClientes,
        catalogo: ServicoCatalogo,
        canal: CanalMensagem,
        *,
        classificador: ClassificadorNecessidade | None = None,
        formatador: FormatadorResposta | None = None,
        relogio: Callable[[], datetime] | None = None,
        tempo_inatividade: timedelta = timedelta(minutes=30),
    ) -> None:
        self._atendimentos = atendimentos
        self._clientes = clientes
        self._catalogo = catalogo
        self._canal = canal
        self._classificador = classificador or ClassificadorNecessidade()
        self._formatador = formatador or FormatadorResposta()
        self._relogio = relogio or datetime.now
        self._tempo_inatividade = tempo_inatividade

    # ============================================================ cliente
    def receber_mensagem(self, numero: str, texto: str) -> Atendimento:
        """Ponto de entrada das mensagens recebidas do WhatsApp."""
        agora = self._relogio()
        cliente = self._clientes.obter_ou_criar(numero)
        existente = self._atendimentos.obter_ativo_por_cliente(cliente.numero_whatsapp)
        novo = existente is None
        atendimento = existente or Atendimento(cliente, inicio=agora)
        atendimento.registrar_mensagem(AUTOR_CLIENTE, texto, data_hora=agora)

        respostas: list[_Resposta] = []
        encerrar = False
        if atendimento.status is StatusAtendimento.AGUARDANDO_ATENDENTE:
            respostas.append(_Resposta(self._formatador.aguardando_na_fila()))
        elif atendimento.em_atendimento_automatico:
            encerrar = self._responder_automaticamente(atendimento, texto, novo, respostas)
        # Em atendimento humano: a mensagem fica no histórico para o atendente.

        enviado = self._enviar(atendimento, respostas)
        if encerrar and enviado and atendimento.em_atendimento_automatico:
            atendimento.encerrar(self._relogio())
        return self._atendimentos.salvar(atendimento)

    def _responder_automaticamente(
        self, atendimento: Atendimento, texto: str, novo: bool, respostas: list
    ) -> bool:
        """Aplica o fluxo da Figura 8. Retorna ``True`` se o atendimento deve ser encerrado."""
        necessidade, codigo = self._classificador.classificar(texto)
        if novo:
            respostas.append(_Resposta(self._formatador.saudacao()))

        if necessidade is Necessidade.CONSULTAR_PRODUTO:
            if codigo is None:
                respostas.append(_Resposta(self._formatador.automatica("Envie o código do produto.")))
            else:
                self._apresentar_produto(atendimento, codigo, respostas)
        elif necessidade is Necessidade.FALAR_ATENDENTE:
            motivo = (
                MotivoEncaminhamento.CODIGO_NAO_LOCALIZADO
                if atendimento.codigo_nao_localizado
                else MotivoEncaminhamento.SOLICITACAO_CLIENTE
            )
            self._encaminhar(atendimento, motivo, respostas)
        elif necessidade is Necessidade.COMPRAR:
            if codigo:
                # Código inválido não impede a compra: o atendente confirma o produto.
                with suppress(ErroProdutoNaoEncontrado):
                    atendimento.registrar_consulta(self._catalogo.consultar_por_codigo(codigo))
            self._encaminhar(atendimento, MotivoEncaminhamento.COMPRA_PAGAMENTO, respostas)
        elif necessidade is Necessidade.ENCERRAR:
            respostas.append(_Resposta(self._formatador.despedida()))
            return True
        elif novo:
            respostas.append(_Resposta(self._formatador.opcoes()))
        else:
            # Dúvida fora do catálogo: encaminha sem bloquear o cliente (seção 4.6, d).
            self._encaminhar(atendimento, MotivoEncaminhamento.DUVIDA_NAO_ATENDIDA, respostas)
        return False

    def _apresentar_produto(self, atendimento: Atendimento, codigo: str, respostas: list) -> None:
        try:
            produto = self._catalogo.consultar_por_codigo(codigo)  # RN02, RN04: dados atuais
        except ErroProdutoNaoEncontrado:
            atendimento.registrar_codigo_nao_localizado(codigo)
            respostas.append(_Resposta(self._formatador.codigo_nao_localizado(codigo)))  # RN05
            return
        atendimento.registrar_consulta(produto)
        respostas.append(_Resposta(self._formatador.bloco_produto(produto)))  # RF11, RF13
        for posicao, imagem in enumerate(produto.imagens, start=1):  # RF12
            respostas.append(
                _Resposta(imagem=imagem.arquivo, legenda=self._formatador.legenda_imagem(produto, posicao))
            )
        respostas.append(_Resposta(self._formatador.opcoes()))  # RN06

    def _encaminhar(self, atendimento: Atendimento, motivo: MotivoEncaminhamento, respostas: list) -> None:
        respostas.append(_Resposta(self._formatador.aviso_transferencia(motivo)))  # RN12
        atendimento.encaminhar(motivo)  # RF14, RN13

    def _enviar(self, atendimento: Atendimento, respostas: Iterable[_Resposta]) -> bool:
        """Envia as respostas; em falha do canal aciona a contingência manual (RN10)."""
        numero = atendimento.cliente.numero_whatsapp
        for resposta in respostas:
            try:
                if resposta.imagem:
                    self._canal.enviar_imagem(numero, resposta.imagem, resposta.legenda)
                    conteudo = f"[imagem] {resposta.imagem}"
                else:
                    self._canal.enviar_texto(numero, resposta.texto)
                    conteudo = resposta.texto
            except ErroCanalIndisponivel:
                atendimento.registrar_mensagem(
                    AUTOR_SISTEMA,
                    "Falha no envio pelo WhatsApp: atendimento segue manualmente (RN10).",
                    data_hora=self._relogio(),
                )
                if atendimento.em_atendimento_automatico:
                    atendimento.encaminhar(MotivoEncaminhamento.FALHA_INTEGRACAO)
                return False
            atendimento.registrar_mensagem(
                AUTOR_SISTEMA, conteudo, automatica=True, data_hora=self._relogio()
            )
        return True

    # ============================================================ fila humana
    def listar_fila(self, usuario: Usuario) -> list[Atendimento]:
        """UC03, passo 2: conversas encaminhadas, das mais antigas para as mais recentes."""
        usuario.exigir(usuario.pode_atender(), "visualizar a fila de atendimentos")
        return self._atendimentos.listar_fila()

    def obter(self, usuario: Usuario, id_atendimento: int) -> Atendimento:
        usuario.exigir(usuario.pode_atender() or usuario.pode_consultar_registros(), "consultar atendimentos")
        return self._obter(id_atendimento)

    def assumir(self, usuario: Usuario, id_atendimento: int) -> Atendimento:
        """UC03: o estado é relido do banco, detectando conversa já assumida (A1)."""
        atendimento = self._obter(id_atendimento)
        atendimento.assumir(usuario)
        atendimento.registrar_mensagem(
            AUTOR_SISTEMA, f"Conversa assumida por {usuario.nome}.", data_hora=self._relogio()
        )
        self._enviar_humano(
            atendimento, f"Olá! Aqui é {usuario.nome}, da Polo Moda Masculina. Como posso ajudar?", usuario
        )
        return self._atendimentos.salvar(atendimento)

    def responder_cliente(self, usuario: Usuario, id_atendimento: int, texto: str) -> bool:
        """Mensagem do atendente responsável. Retorna ``False`` se o canal falhou (RN10)."""
        atendimento = self._obter(id_atendimento)
        if atendimento.responsavel != usuario:
            raise ErroPermissaoNegada("Somente o atendente responsável pode responder esta conversa.")
        enviado = self._enviar_humano(atendimento, texto, usuario)
        self._atendimentos.salvar(atendimento)
        return enviado

    def _enviar_humano(self, atendimento: Atendimento, texto: str, usuario: Usuario) -> bool:
        atendimento.registrar_mensagem(usuario.login, texto, data_hora=self._relogio())
        try:
            self._canal.enviar_texto(atendimento.cliente.numero_whatsapp, texto)
            return True
        except ErroCanalIndisponivel:
            atendimento.registrar_mensagem(
                AUTOR_SISTEMA,
                "Falha no envio pelo WhatsApp: contate o cliente manualmente (RN10).",
                data_hora=self._relogio(),
            )
            return False

    def confirmar_pagamento(self, usuario: Usuario, id_atendimento: int) -> Atendimento:
        """UC04, passos 1–2. O sistema não confirma pagamentos; registra a confirmação da loja (RN11)."""
        atendimento = self._obter(id_atendimento)
        atendimento.confirmar_pagamento(usuario)
        atendimento.registrar_mensagem(
            AUTOR_SISTEMA, f"Pagamento confirmado pela loja ({usuario.nome}).", data_hora=self._relogio()
        )
        return self._atendimentos.salvar(atendimento)

    def registrar_recebimento(self, usuario: Usuario, id_atendimento: int, tipo) -> Atendimento:
        """UC04, passos 3–4 (RF16, RN08)."""
        atendimento = self._obter(id_atendimento)
        registro = atendimento.registrar_recebimento(tipo, usuario, self._relogio())
        self._atendimentos.salvar(atendimento)
        # O registro já foi gravado; se o canal falhar, a loja avisa o cliente manualmente (RN10).
        with suppress(ErroCanalIndisponivel):
            self._canal.enviar_texto(
                atendimento.cliente.numero_whatsapp,
                f"Compra registrada: {registro.tipo.rotulo}. Obrigado pela preferência!",
            )
        return atendimento

    def encerrar(self, usuario: Usuario, id_atendimento: int) -> Atendimento:
        """Encerramento sem compra pelo atendente (Figura 9)."""
        usuario.exigir(usuario.pode_atender(), "encerrar atendimentos")
        atendimento = self._obter(id_atendimento)
        atendimento.encerrar(self._relogio())
        return self._atendimentos.salvar(atendimento)

    def registrar_atendimento_manual(
        self, usuario: Usuario, numero: str, codigos: Iterable[str] = (), observacao: str = ""
    ) -> Atendimento:
        """Contingência do RN10: registra um atendimento feito fora do sistema (A3 do UC01)."""
        usuario.exigir(usuario.pode_atender(), "registrar atendimentos")
        cliente = self._clientes.obter_ou_criar(numero)
        atendimento = self._atendimentos.obter_ativo_por_cliente(cliente.numero_whatsapp) or Atendimento(
            cliente, inicio=self._relogio()
        )
        for codigo in codigos:
            atendimento.registrar_consulta(self._catalogo.obter(codigo))
        texto = "Registro manual" + (f": {observacao}" if observacao else ".")
        atendimento.registrar_mensagem(usuario.login, texto, data_hora=self._relogio())
        if atendimento.em_atendimento_automatico:
            atendimento.encaminhar(MotivoEncaminhamento.REGISTRO_MANUAL)
        if atendimento.status is StatusAtendimento.AGUARDANDO_ATENDENTE:
            atendimento.assumir(usuario)
        return self._atendimentos.salvar(atendimento)

    def encerrar_inativos(self) -> int:
        """Encerra conversas automáticas sem atividade (Figura 9: 'inatividade')."""
        agora = self._relogio()
        encerrados = 0
        for atendimento in self._atendimentos.listar(status=[StatusAtendimento.ATENDIMENTO_AUTOMATICO]):
            if agora - atendimento.ultima_atividade > self._tempo_inatividade:
                atendimento.encerrar(agora)
                self._atendimentos.salvar(atendimento)
                encerrados += 1
        return encerrados

    def _obter(self, id_atendimento: int) -> Atendimento:
        atendimento = self._atendimentos.obter(id_atendimento)
        if atendimento is None:
            raise ErroRegistroNaoEncontrado(f"Atendimento {id_atendimento} não encontrado.")
        return atendimento
