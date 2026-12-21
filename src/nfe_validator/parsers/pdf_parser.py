"""Extração de dados de PDFs de notas fiscais (baseada em rótulos).

Importante: PDFs não têm layout padronizado. Este parser reconhece PDFs de
texto com linhas no formato ``Rótulo: valor`` (como os gerados em
``scripts/generate_samples.py``). PDFs escaneados (imagem) exigiriam OCR, que
está fora do escopo e é sinalizado como erro explícito.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from ..exceptions import FileReadError, ParseError, UnsupportedDocumentError
from ..models import NFE, NFSE, Invoice, Item

log = logging.getLogger(__name__)

_ITEM_RE = re.compile(
    r"^\s*\d+\s+(?P<desc>.+?)\s+(?P<cfop>\d{4})\s+"
    r"(?P<qtd>[\d.,]+)\s+(?P<unit>[\d.,]+)\s+(?P<total>[\d.,]+)\s*$",
    re.MULTILINE,
)


def parse_br_decimal(raw: str | None) -> Decimal | None:
    """Converte '1.234,56' / 'R$ 1.234,56' em Decimal('1234.56')."""
    if raw is None:
        return None
    cleaned = raw.replace("R$", "").replace("%", "").strip().replace(".", "").replace(",", ".")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        raise ParseError(f"Número inválido no PDF: {raw!r}") from None


def extract_text(path: Path) -> str:
    try:
        reader = PdfReader(str(path))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except FileNotFoundError as exc:
        raise FileReadError(f"Arquivo não encontrado: {path}") from exc
    except (PyPdfError, ValueError, OSError) as exc:
        raise ParseError(f"PDF ilegível ou corrompido: {exc}") from exc
    if not text.strip():
        raise ParseError("PDF sem camada de texto (provavelmente escaneado; OCR não suportado)")
    return text


def _field(text: str, label: str) -> str | None:
    match = re.search(rf"^\s*{label}\s*:\s*(.+?)\s*$", text, re.MULTILINE | re.IGNORECASE)
    return match.group(1) if match else None


def parse_pdf(path: Path) -> Invoice:
    text = extract_text(path)
    upper = text.upper()
    if "DANFE" in upper or "NF-E" in upper and "NFS-E" not in upper:
        tipo = NFE
    elif "NFS-E" in upper or "NOTA FISCAL DE SERVIÇO" in upper:
        tipo = NFSE
    else:
        raise UnsupportedDocumentError("PDF não identificado como DANFE (NF-e) nem NFS-e")
    log.debug("%s: PDF identificado como %s", path.name, tipo)

    emissao = _field(text, "Data de Emissão")
    try:
        data = datetime.strptime(emissao, "%d/%m/%Y").date() if emissao else None
    except ValueError:
        raise ParseError(f"Data inválida no PDF: {emissao!r}") from None

    key_match = re.search(r"Chave de Acesso\s*:\s*([0-9A-Za-z ]{44,60})", text)
    chave = re.sub(r"\s", "", key_match.group(1))[:44] if key_match else None

    dec = lambda label: parse_br_decimal(_field(text, label))  # noqa: E731

    invoice = Invoice(
        tipo=tipo,
        formato="pdf",
        source=path,
        numero=_field(text, "Número"),
        serie=_field(text, "Série"),
        chave=chave,
        data_emissao=data,
        emitente_nome=_field(text, "Emitente") or _field(text, "Prestador"),
        emitente_doc=_field(text, "CNPJ Emitente") or _field(text, "CNPJ Prestador"),
        emitente_uf=_field(text, "UF Emitente"),
        destinatario_nome=_field(text, "Destinatário") or _field(text, "Tomador"),
        destinatario_doc=_field(text, "CPF/CNPJ Destinatário") or _field(text, "CPF/CNPJ Tomador"),
        destinatario_uf=_field(text, "UF Destinatário"),
    )

    if tipo == NFE:
        invoice.valor_produtos = dec("Valor dos Produtos")
        invoice.valor_desconto = dec("Desconto")
        invoice.valor_frete = dec("Frete")
        invoice.valor_seguro = dec("Seguro")
        invoice.valor_outras = dec("Outras Despesas")
        invoice.valor_st = dec("Valor ST")
        invoice.valor_ipi = dec("Valor IPI")
        invoice.valor_total = dec("Valor Total da Nota")
        for m in _ITEM_RE.finditer(text):
            invoice.itens.append(
                Item(
                    descricao=m["desc"],
                    cfop=m["cfop"],
                    quantidade=parse_br_decimal(m["qtd"]),
                    valor_unitario=parse_br_decimal(m["unit"]),
                    valor_total=parse_br_decimal(m["total"]),
                )
            )
    else:
        invoice.valor_produtos = dec("Valor dos Serviços")
        invoice.valor_deducoes = dec("Deduções")
        invoice.valor_desconto = dec("Descontos")
        invoice.valor_retencoes = dec("Retenções")
        invoice.iss_base = dec("Base de Cálculo")
        invoice.iss_aliquota = dec("Alíquota ISS")
        invoice.iss_valor = dec("Valor ISS")
        invoice.iss_retido = (_field(text, "ISS Retido") or "").strip().lower().startswith("s")
        invoice.valor_total = dec("Valor Líquido")
    return invoice
