"""Consulta dos registros de atendimento (RF17, UC07, RN09)."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from polo_moda.exceptions import ErroValidacao
from polo_moda.models import Atendimento, StatusAtendimento, Usuario
from polo_moda.persistence.repositorios import RepositorioAtendimentos


@dataclass(frozen=True)
class RegistroAtendimento:
    """Visão resumida de um atendimento, com dados pessoais minimizados (RN09)."""

    id: int
    data_hora: datetime
    cliente: str
    produtos: tuple
    motivo: str
    status: str
    forma_recebimento: str
    responsavel: str

    @classmethod
    def de_atendimento(cls, atendimento: Atendimento) -> "RegistroAtendimento":
        if atendimento.id is None:
            raise ErroValidacao("Somente atendimentos gravados geram registro.")
        registro = atendimento.registro_recebimento
        return cls(
            id=atendimento.id,
            data_hora=atendimento.inicio,
            cliente=atendimento.cliente.numero_mascarado,
            produtos=tuple(p.codigo for p in atendimento.produtos_consultados),
            motivo=atendimento.motivo.rotulo if atendimento.motivo else "–",
            status=atendimento.status.rotulo,
            forma_recebimento=registro.tipo.rotulo if registro else "–",
            responsavel=(atendimento.responsavel.nome or "–") if atendimento.responsavel else "–",
        )

    def __str__(self) -> str:
        produtos = ", ".join(self.produtos) or "–"
        return (
            f"#{self.id} {self.data_hora:%d/%m/%Y %H:%M} | cliente {self.cliente} | produtos: {produtos} | "
            f"motivo: {self.motivo} | {self.status} | recebimento: {self.forma_recebimento}"
        )


class ServicoRegistros:
    """Filtra os atendimentos por período e status (Gestor e Administrador)."""

    def __init__(self, atendimentos: RepositorioAtendimentos) -> None:
        self._atendimentos = atendimentos

    def filtrar(
        self, usuario: Usuario, inicio: date | None = None, fim: date | None = None, status=None
    ) -> list[RegistroAtendimento]:
        usuario.exigir(usuario.pode_consultar_registros(), "consultar registros de atendimento")
        if inicio and fim and inicio > fim:
            raise ErroValidacao("A data inicial deve ser anterior ou igual à data final.")
        desde = datetime.combine(inicio, time.min) if inicio else None
        ate = datetime.combine(fim + timedelta(days=1), time.min) if fim else None
        lista_status = None
        if status is not None:
            itens = [status] if isinstance(status, (str, StatusAtendimento)) else list(status)
            lista_status = [StatusAtendimento.converter(s) for s in itens]
        return [
            RegistroAtendimento.de_atendimento(a)
            for a in self._atendimentos.listar(status=lista_status, desde=desde, ate=ate)
        ]

    def contagem_por_status(
        self, usuario: Usuario, inicio: date | None = None, fim: date | None = None
    ) -> dict:
        contagem = Counter(r.status for r in self.filtrar(usuario, inicio, fim))
        return {s.rotulo: contagem.get(s.rotulo, 0) for s in StatusAtendimento}
