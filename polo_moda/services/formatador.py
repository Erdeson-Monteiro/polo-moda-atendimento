"""Textos das respostas automáticas enviadas ao cliente."""

from polo_moda.models import Disponibilidade, MotivoEncaminhamento, Produto


class FormatadorResposta:
    """Monta as mensagens do atendimento automatizado.

    Toda resposta automática recebe o prefixo ``PREFIXO`` (RF09) e, após cada
    resposta, as opções de continuidade ficam visíveis (RN06).
    """

    PREFIXO = "[Resposta automática]"
    OPCOES = "Responda: 1 - Enviar outro código | 2 - Falar com atendente | 3 - Quero comprar"

    def automatica(self, texto: str) -> str:
        return f"{self.PREFIXO} {texto}"

    def saudacao(self) -> str:
        return self.automatica(
            "Olá! Você está falando com o atendimento automático da Polo Moda Masculina. "
            "Envie o código do produto divulgado no Instagram para receber fotos, preço e disponibilidade."
        )

    def bloco_produto(self, produto: Produto) -> str:
        """Bloco único com nome, preço, tamanhos, cores e disponibilidade (RF11, RF13)."""
        linhas = [
            f"*{produto.nome}* (código {produto.codigo})",
            f"Preço: {produto.preco_formatado}",
        ]
        if produto.descricao:
            linhas.append(produto.descricao)
        linhas.append(f"Tamanhos: {', '.join(produto.tamanhos) or 'único'}")
        linhas.append(f"Cores: {', '.join(produto.cores) or 'conforme foto'}")
        linhas.append(f"Disponibilidade: {produto.disponibilidade_atual.rotulo}")
        if produto.variacoes and produto.esta_disponivel:
            detalhes = "; ".join(
                f"{v.tamanho}/{v.cor}: {v.disponibilidade.rotulo}" for v in produto.variacoes
            )
            linhas.append(f"Variações: {detalhes}")
        if produto.disponibilidade_atual is Disponibilidade.INDISPONIVEL:
            linhas.append(
                "Este produto está indisponível no momento. "
                "Não realizamos reserva pelo atendimento automático."
            )
        elif produto.disponibilidade_atual is Disponibilidade.BAIXO_ESTOQUE:
            linhas.append("Poucas unidades. A disponibilidade não garante reserva.")
        return self.automatica("\n".join(linhas))

    def legenda_imagem(self, produto: Produto, posicao: int) -> str:
        return f"{produto.nome} – foto {posicao}/{len(produto.imagens)}"

    def opcoes(self) -> str:
        return self.automatica(self.OPCOES)

    def codigo_nao_localizado(self, codigo: str) -> str:
        """Resposta do RN05: pede correção e oferece atendente."""
        return self.automatica(
            f"Não localizamos o código {codigo}. Confira o código na publicação e envie novamente, "
            "ou responda 2 para falar com um atendente."
        )

    def nao_entendido(self) -> str:
        return self.automatica("Não entendi sua mensagem. Envie o código do produto ou escolha uma opção.")

    def aviso_transferencia(self, motivo: MotivoEncaminhamento) -> str:
        """Avisa o cliente antes da transferência (RN12)."""
        if motivo is MotivoEncaminhamento.COMPRA_PAGAMENTO:
            texto = "Ótimo! Vou transferir você para um atendente, que vai concluir a compra e o pagamento."
        else:
            texto = "Vou transferir você para um atendente. Aguarde, em breve você será atendido."
        return self.automatica(texto)

    def aguardando_na_fila(self) -> str:
        return self.automatica("Sua conversa já está na fila. Um atendente responderá em breve.")

    def despedida(self) -> str:
        return self.automatica("Obrigado pelo contato! Quando quiser, envie outro código.")
