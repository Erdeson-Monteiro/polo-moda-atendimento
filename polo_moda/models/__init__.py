"""Camada de modelo: entidades do domínio derivadas da Figura 10."""

from polo_moda.models.atendimento import Atendimento
from polo_moda.models.base import IdentificavelMixin, Pessoa
from polo_moda.models.cliente import Cliente
from polo_moda.models.enums import (
    Disponibilidade,
    MotivoEncaminhamento,
    Necessidade,
    Perfil,
    StatusAtendimento,
    TipoRecebimento,
)
from polo_moda.models.imagem import Imagem
from polo_moda.models.mensagem import Mensagem
from polo_moda.models.produto import Produto
from polo_moda.models.registro_recebimento import RegistroRecebimento
from polo_moda.models.usuario import Administrador, Atendente, Gestor, Usuario, criar_usuario
from polo_moda.models.variacao import Variacao

__all__ = [
    "Administrador",
    "Atendente",
    "Atendimento",
    "Cliente",
    "Disponibilidade",
    "Gestor",
    "IdentificavelMixin",
    "Imagem",
    "Mensagem",
    "MotivoEncaminhamento",
    "Necessidade",
    "Perfil",
    "Pessoa",
    "Produto",
    "RegistroRecebimento",
    "StatusAtendimento",
    "TipoRecebimento",
    "Usuario",
    "Variacao",
    "criar_usuario",
]
