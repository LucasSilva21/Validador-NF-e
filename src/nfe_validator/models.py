"""Modelos de dados."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any

NFE = "NF-e"
NFSE = "NFS-e"


class Severity(str, Enum):
    ERROR = "ERRO"
    WARNING = "AVISO"


@dataclass(frozen=True)
class Issue:
    severity: Severity
    code: str
    field: str
    message: str


@dataclass
class Item:
    descricao: str = ""
    cfop: str | None = None
    quantidade: Decimal | None = None
    valor_unitario: Decimal | None = None
    valor_total: Decimal | None = None


@dataclass
class Invoice:
    """Representação comum a NF-e (produtos) e NFS-e (serviços)."""

    tipo: str
    formato: str  # "xml" | "pdf"
    source: Path
    numero: str | None = None
    serie: str | None = None
    chave: str | None = None
    data_emissao: date | None = None
    tipo_operacao: str | None = None  # NF-e: "0" entrada, "1" saída

    emitente_doc: str | None = None
    emitente_nome: str | None = None
    emitente_uf: str | None = None
    destinatario_doc: str | None = None
    destinatario_nome: str | None = None
    destinatario_uf: str | None = None

    itens: list[Item] = field(default_factory=list)

    # Totais (NF-e: produtos; NFS-e: serviços em ``valor_produtos``)
    valor_produtos: Decimal | None = None
    valor_desconto: Decimal | None = None
    valor_frete: Decimal | None = None
    valor_seguro: Decimal | None = None
    valor_outras: Decimal | None = None
    valor_st: Decimal | None = None
    valor_ipi: Decimal | None = None
    valor_total: Decimal | None = None  # vNF / ValorLiquidoNfse

    # Específicos de NFS-e
    valor_deducoes: Decimal | None = None
    valor_retencoes: Decimal | None = None
    iss_base: Decimal | None = None
    iss_aliquota: Decimal | None = None  # em %, ex.: Decimal("5")
    iss_valor: Decimal | None = None
    iss_retido: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Dicionário serializável em JSON."""

        def conv(value: Any) -> Any:
            if isinstance(value, Decimal):
                return str(value)
            if isinstance(value, (date, Path)):
                return value.isoformat() if isinstance(value, date) else str(value)
            if isinstance(value, Item):
                return {k: conv(v) for k, v in vars(value).items()}
            if isinstance(value, list):
                return [conv(v) for v in value]
            return value

        return {k: conv(v) for k, v in vars(self).items()}


@dataclass
class FileResult:
    """Resultado do processamento de um único arquivo."""

    source: Path
    invoice: Invoice | None = None
    issues: list[Issue] = field(default_factory=list)
    error: str | None = None  # falha de leitura/parse

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity is Severity.ERROR]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity is Severity.WARNING]

    @property
    def status(self) -> str:
        if self.error:
            return "FALHA NA LEITURA"
        if self.errors:
            return "INVÁLIDA"
        if self.warnings:
            return "COM AVISOS"
        return "VÁLIDA"
