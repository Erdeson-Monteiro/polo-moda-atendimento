"""Interface de terminal: simulação do WhatsApp e painel interno.

O menu do painel é montado a partir das permissões do usuário logado
(``pode_manter_catalogo``, ``pode_atender`` etc.), aproveitando o polimorfismo
das subclasses de ``Usuario``.
"""

from collections.abc import Callable
from datetime import datetime

from polo_moda.exceptions import ErroSessaoExpirada, ErroSistema, ErroValidacao
from polo_moda.models import (
    Cliente,
    Disponibilidade,
    Perfil,
    Produto,
    StatusAtendimento,
    TipoRecebimento,
    Usuario,
)
from polo_moda.sistema import Sistema


class InterfaceTerminal:
    """Menus de texto. ``entrada`` e ``saida`` podem ser substituídas nos testes."""

    def __init__(
        self,
        sistema: Sistema,
        entrada: Callable[[str], str] | None = None,
        saida: Callable[[str], None] | None = None,
    ) -> None:
        self._sistema = sistema
        # Resolvidos na criação do objeto (e não na definição da classe) para permitir substituição.
        self._entrada = entrada or input
        self._saida = saida or print

    # ------------------------------------------------------------ utilidades
    def _ler(self, rotulo: str) -> str:
        return self._entrada(rotulo).strip()

    def _ler_opcional(self, rotulo: str):
        valor = self._ler(rotulo)
        return valor or None

    def _escolher(self, rotulo: str, opcoes: list):
        for indice, opcao in enumerate(opcoes, start=1):
            self._saida(f"  {indice}. {getattr(opcao, 'rotulo', opcao)}")
        escolha = self._ler(rotulo)
        if not escolha.isdigit() or not 1 <= int(escolha) <= len(opcoes):
            raise ErroValidacao("Opção inválida.")
        return opcoes[int(escolha) - 1]

    def _ler_data(self, rotulo: str):
        texto = self._ler(rotulo)
        if not texto:
            return None
        try:
            return datetime.strptime(texto, "%d/%m/%Y").date()
        except ValueError:
            raise ErroValidacao("Data inválida: use dd/mm/aaaa.") from None

    def _titulo(self, texto: str) -> None:
        self._saida(f"\n=== {texto} ===")

    # ---------------------------------------------------------- menu principal
    def executar(self) -> None:
        self._titulo("Polo Moda Masculina – Atendimento e Vendas pelo WhatsApp")
        while True:
            self._saida("\n1. Simular cliente no WhatsApp\n2. Acessar painel interno\n0. Sair")
            opcao = self._ler("Opção: ")
            if opcao == "1":
                self._simular_cliente()
            elif opcao == "2":
                self._painel()
            elif opcao == "0":
                self._saida("Até logo!")
                return
            else:
                self._saida("Opção inválida.")

    def _simular_cliente(self) -> None:
        self._titulo("Simulação do WhatsApp")
        numero = self._ler("Número do cliente (ex.: 99 98888-7777): ")
        try:
            Cliente.normalizar_numero(numero)
        except ErroSistema as erro:
            self._saida(str(erro))
            return
        self._saida(
            "Digite as mensagens do cliente (ex.: 'Tenho interesse no produto 1042'). 'voltar' encerra."
        )
        while True:
            texto = self._ler("\nCliente: ")
            if texto.lower() == "voltar":
                return
            if not texto:
                continue
            try:
                atendimento = self._sistema.atendimento.receber_mensagem(numero, texto)
                self._saida(f"  (status: {atendimento.status.rotulo})")
            except ErroSistema as erro:
                self._saida(f"Erro: {erro}")

    # ------------------------------------------------------------------ painel
    def _painel(self) -> None:
        self._titulo("Painel interno – login")
        login = self._ler("Login: ")
        senha = self._ler("Senha: ")
        try:
            sessao = self._sistema.autenticacao.autenticar(login, senha)
        except ErroSistema as erro:
            self._saida(str(erro))
            return
        while True:
            try:
                usuario = sessao.usuario_autenticado()
            except ErroSessaoExpirada as erro:
                self._saida(str(erro))
                return
            opcoes = self._opcoes_menu(usuario)
            self._titulo(f"Painel – {usuario}")
            for indice, (rotulo, _) in enumerate(opcoes, start=1):
                self._saida(f"{indice}. {rotulo}")
            self._saida("0. Sair do painel")
            escolha = self._ler("Opção: ")
            if escolha == "0":
                sessao.encerrar()
                return
            if not escolha.isdigit() or not 1 <= int(escolha) <= len(opcoes):
                self._saida("Opção inválida.")
                continue
            try:
                opcoes[int(escolha) - 1][1](usuario)
            except ErroSistema as erro:
                self._saida(f"Erro: {erro}")

    def _opcoes_menu(self, usuario: Usuario) -> list:
        opcoes = []
        if usuario.pode_manter_catalogo() or usuario.pode_alterar_disponibilidade():
            opcoes += [
                ("Listar/buscar produtos", self._listar_produtos),
                ("Ver produto e prévia da mensagem", self._ver_produto),
                ("Alterar disponibilidade", self._alterar_disponibilidade),
            ]
        if usuario.pode_manter_catalogo():
            opcoes += [
                ("Cadastrar produto", self._cadastrar_produto),
                ("Editar nome/descrição/preço", self._editar_produto),
                ("Adicionar imagem", self._adicionar_imagem),
                ("Adicionar variação", self._adicionar_variacao),
                ("Publicar/despublicar produto", self._publicacao),
                ("Excluir produto", self._excluir_produto),
            ]
        if usuario.pode_atender():
            opcoes += [
                ("Fila de atendimentos", self._ver_fila),
                ("Assumir conversa", self._assumir),
                ("Ver histórico de conversa", self._historico),
                ("Responder cliente", self._responder),
                ("Confirmar pagamento", self._confirmar_pagamento),
                ("Registrar retirada/entrega", self._registrar_recebimento),
                ("Encerrar atendimento", self._encerrar),
                ("Registrar atendimento manual (contingência)", self._registro_manual),
            ]
        if usuario.pode_consultar_registros():
            opcoes += [("Consultar registros de atendimento", self._consultar_registros)]
        if usuario.pode_gerenciar_usuarios():
            opcoes += [
                ("Listar usuários", self._listar_usuarios),
                ("Cadastrar usuário", self._cadastrar_usuario),
            ]
        return opcoes

    # ---------------------------------------------------------------- catálogo
    def _listar_produtos(self, usuario: Usuario) -> None:
        termo = self._ler("Buscar por nome ou código (Enter = todos): ")
        produtos = self._sistema.catalogo.buscar(usuario, termo)
        if not produtos:
            self._saida("Nenhum produto encontrado.")
        for produto in produtos:
            marca = "" if produto.publicado else " [não publicado]"
            self._saida(f"  {produto}{marca}")

    def _ver_produto(self, usuario: Usuario) -> None:
        for linha in self._sistema.catalogo.pre_visualizar(usuario, self._ler("Código: ")):
            self._saida(linha)

    def _alterar_disponibilidade(self, usuario: Usuario) -> None:
        codigo = self._ler("Código: ")
        tamanho = self._ler_opcional("Tamanho da variação (Enter = produto inteiro): ")
        cor = self._ler("Cor da variação: ") if tamanho else None
        disponibilidade = self._escolher("Nova disponibilidade: ", list(Disponibilidade))
        produto = self._sistema.catalogo.alterar_disponibilidade(
            usuario, codigo, disponibilidade, tamanho, cor
        )
        self._saida(f"Atualizado: {produto}")

    def _cadastrar_produto(self, usuario: Usuario) -> None:
        produto = Produto(
            self._ler("Código: "),
            self._ler("Nome: "),
            self._ler("Preço (ex.: 129,90): "),
            self._ler("Descrição (opcional): "),
        )
        produto.disponibilidade = self._escolher("Disponibilidade: ", list(Disponibilidade))
        while arquivo := self._ler("Arquivo de imagem (Enter para terminar): "):
            produto.adicionar_imagem(arquivo)
        while tamanho := self._ler("Tamanho da variação (Enter para terminar): "):
            produto.adicionar_variacao(tamanho, self._ler("Cor: "))
        publicar = self._ler("Publicar agora? (s/n): ").lower() == "s"
        self._sistema.catalogo.cadastrar_produto(usuario, produto, publicar=publicar)
        self._saida(f"Produto cadastrado: {produto}")

    def _editar_produto(self, usuario: Usuario) -> None:
        codigo = self._ler("Código: ")
        produto = self._sistema.catalogo.editar_produto(
            usuario,
            codigo,
            nome=self._ler_opcional("Novo nome (Enter mantém): "),
            descricao=self._ler_opcional("Nova descrição (Enter mantém): "),
            preco=self._ler_opcional("Novo preço (Enter mantém): "),
        )
        self._saida(f"Atualizado: {produto}")

    def _adicionar_imagem(self, usuario: Usuario) -> None:
        produto = self._sistema.catalogo.adicionar_imagem(
            usuario, self._ler("Código: "), self._ler("Arquivo: ")
        )
        self._saida(f"Imagens: {', '.join(i.arquivo for i in produto.imagens)}")

    def _adicionar_variacao(self, usuario: Usuario) -> None:
        codigo = self._ler("Código: ")
        produto = self._sistema.catalogo.adicionar_variacao(
            usuario, codigo, self._ler("Tamanho: "), self._ler("Cor: ")
        )
        self._saida("Variações: " + "; ".join(str(v) for v in produto.variacoes))

    def _publicacao(self, usuario: Usuario) -> None:
        codigo = self._ler("Código: ")
        if self._ler("1 = publicar, 2 = despublicar: ") == "1":
            produto = self._sistema.catalogo.publicar(usuario, codigo)
        else:
            produto = self._sistema.catalogo.despublicar(usuario, codigo)
        self._saida(f"{produto} – publicado: {'sim' if produto.publicado else 'não'}")

    def _excluir_produto(self, usuario: Usuario) -> None:
        codigo = self._ler("Código: ")
        self._sistema.catalogo.excluir_produto(usuario, codigo)
        self._saida(f"Produto {codigo} excluído.")

    # ------------------------------------------------------------------- fila
    def _ver_fila(self, usuario: Usuario) -> None:
        fila = self._sistema.atendimento.listar_fila(usuario)
        if not fila:
            self._saida("Fila vazia.")
        for atendimento in fila:
            self._saida(f"  {atendimento}")

    def _ler_id(self) -> int:
        texto = self._ler("Número do atendimento: ").lstrip("#")
        if not texto.isdigit():
            raise ErroValidacao("Informe um número de atendimento válido.")
        return int(texto)

    def _assumir(self, usuario: Usuario) -> None:
        atendimento = self._sistema.atendimento.assumir(usuario, self._ler_id())
        self._saida(f"Assumido: {atendimento}")
        self._mostrar_historico(atendimento)

    def _historico(self, usuario: Usuario) -> None:
        self._mostrar_historico(self._sistema.atendimento.obter(usuario, self._ler_id()))

    def _mostrar_historico(self, atendimento) -> None:
        self._saida(f"Histórico ({len(atendimento)} mensagens):")
        for mensagem in atendimento.mensagens:
            self._saida(f"  {mensagem}")

    def _responder(self, usuario: Usuario) -> None:
        id_atendimento = self._ler_id()
        if self._sistema.atendimento.responder_cliente(usuario, id_atendimento, self._ler("Mensagem: ")):
            self._saida("Mensagem enviada.")
        else:
            self._saida("WhatsApp indisponível: mensagem registrada; contate o cliente manualmente.")

    def _confirmar_pagamento(self, usuario: Usuario) -> None:
        atendimento = self._sistema.atendimento.confirmar_pagamento(usuario, self._ler_id())
        self._saida(f"Status: {atendimento.status.rotulo}")

    def _registrar_recebimento(self, usuario: Usuario) -> None:
        id_atendimento = self._ler_id()
        tipo = self._escolher("Forma de recebimento: ", list(TipoRecebimento))
        atendimento = self._sistema.atendimento.registrar_recebimento(usuario, id_atendimento, tipo)
        self._saida(f"Registrado: {atendimento.registro_recebimento}")

    def _encerrar(self, usuario: Usuario) -> None:
        atendimento = self._sistema.atendimento.encerrar(usuario, self._ler_id())
        self._saida(f"Status: {atendimento.status.rotulo}")

    def _registro_manual(self, usuario: Usuario) -> None:
        numero = self._ler("Número do cliente: ")
        codigos = [
            c.strip()
            for c in self._ler("Códigos consultados (separados por vírgula): ").split(",")
            if c.strip()
        ]
        atendimento = self._sistema.atendimento.registrar_atendimento_manual(
            usuario, numero, codigos, self._ler("Observação: ")
        )
        self._saida(f"Registrado: {atendimento}")

    # -------------------------------------------------------- registros/usuários
    def _consultar_registros(self, usuario: Usuario) -> None:
        inicio = self._ler_data("Data inicial dd/mm/aaaa (Enter = sem limite): ")
        fim = self._ler_data("Data final dd/mm/aaaa (Enter = sem limite): ")
        status = None
        if self._ler("Filtrar por status? (s/n): ").lower() == "s":
            status = self._escolher("Status: ", list(StatusAtendimento))
        registros = self._sistema.registros.filtrar(usuario, inicio, fim, status)
        self._saida(f"{len(registros)} registro(s):")
        for registro in registros:
            self._saida(f"  {registro}")

    def _listar_usuarios(self, usuario: Usuario) -> None:
        for item in self._sistema.usuarios.listar(usuario):
            self._saida(f"  {item.login:<15} {item}{'' if item.ativo else ' [inativo]'}")

    def _cadastrar_usuario(self, usuario: Usuario) -> None:
        perfil = self._escolher("Perfil: ", list(Perfil))
        novo = self._sistema.usuarios.cadastrar(
            usuario,
            perfil,
            self._ler("Nome: "),
            self._ler("Login: "),
            self._ler("Senha (mín. 6 caracteres): "),
        )
        self._saida(f"Usuário cadastrado: {novo}")
