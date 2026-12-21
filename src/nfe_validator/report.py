"""Geração do relatório Excel."""

from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .models import FileResult, Severity
from .validators import cfop_description

log = logging.getLogger(__name__)

HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(bold=True, color="FFFFFF")
STATUS_FILL = {
    "VÁLIDA": PatternFill("solid", fgColor="C6EFCE"),
    "COM AVISOS": PatternFill("solid", fgColor="FFEB9C"),
    "INVÁLIDA": PatternFill("solid", fgColor="FFC7CE"),
    "FALHA NA LEITURA": PatternFill("solid", fgColor="D9D9D9"),
}
MONEY = '#,##0.00'


def _num(value):
    return float(value) if isinstance(value, Decimal) else value


def _sheet(wb: Workbook, title: str, headers: list[str], rows: list[list], money_cols: tuple[int, ...] = ()):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for cell in ws[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for row in rows:
        ws.append([_num(v) for v in row])
    for col in money_cols:
        for cell in ws.iter_cols(min_col=col, max_col=col, min_row=2):
            for c in cell:
                c.number_format = MONEY
    ws.freeze_panes = "A2"
    if rows:
        ws.auto_filter.ref = ws.dimensions
    for idx, column in enumerate(ws.columns, start=1):
        width = max(len(str(c.value)) if c.value is not None else 0 for c in column)
        ws.column_dimensions[get_column_letter(idx)].width = min(max(width + 2, 10), 70)
    return ws


def write_report(results: list[FileResult], output: Path) -> Path:
    """Grava o .xlsx com as abas Resumo, Notas, Itens e Problemas."""
    wb = Workbook()
    wb.remove(wb.active)

    counts = Counter(r.status for r in results)
    total_geral = sum((r.invoice.valor_total or Decimal(0) for r in results if r.invoice), Decimal(0))
    resumo = [
        ["Gerado em", datetime.now().strftime("%d/%m/%Y %H:%M")],
        ["Arquivos processados", len(results)],
        *[[status.title(), counts.get(status, 0)] for status in STATUS_FILL],
        ["Valor total das notas lidas (R$)", total_geral],
    ]
    ws = _sheet(wb, "Resumo", ["Indicador", "Valor"], resumo)
    ws.cell(row=ws.max_row, column=2).number_format = MONEY

    notas = []
    for r in results:
        inv = r.invoice
        notas.append([
            r.source.name, inv.tipo if inv else "", inv.formato.upper() if inv else r.source.suffix.lstrip(".").upper(),
            inv.numero if inv else "", inv.serie if inv else "",
            inv.data_emissao.strftime("%d/%m/%Y") if inv and inv.data_emissao else "",
            inv.emitente_doc if inv else "", inv.emitente_nome if inv else "",
            inv.destinatario_doc if inv else "", inv.destinatario_nome if inv else "",
            inv.valor_produtos if inv else None, inv.valor_total if inv else None,
            len(r.errors), len(r.warnings), r.status,
        ])
    ws = _sheet(
        wb, "Notas",
        ["Arquivo", "Tipo", "Formato", "Número", "Série", "Emissão", "CNPJ Emitente", "Emitente",
         "CPF/CNPJ Destinatário", "Destinatário", "Valor Produtos/Serviços", "Valor Total",
         "Erros", "Avisos", "Status"],
        notas, money_cols=(11, 12),
    )
    for row in ws.iter_rows(min_row=2):
        row[-1].fill = STATUS_FILL.get(row[-1].value, PatternFill())

    itens = [
        [r.source.name, n, i.descricao, i.cfop, cfop_description(i.cfop) or "", i.quantidade, i.valor_unitario, i.valor_total]
        for r in results if r.invoice for n, i in enumerate(r.invoice.itens, start=1)
    ]
    _sheet(wb, "Itens", ["Arquivo", "Item", "Descrição", "CFOP", "Descrição CFOP", "Qtd", "Valor Unit.", "Valor Total"],
           itens, money_cols=(7, 8))

    problemas = []
    for r in results:
        if r.error:
            problemas.append([r.source.name, "ERRO", "FALHA_LEITURA", "", r.error])
        problemas.extend([r.source.name, i.severity.value, i.code, i.field, i.message] for i in r.issues)
    ws = _sheet(wb, "Problemas", ["Arquivo", "Severidade", "Código", "Campo", "Descrição"], problemas)
    for row in ws.iter_rows(min_row=2):
        row[1].fill = STATUS_FILL["INVÁLIDA"] if row[1].value == Severity.ERROR.value else STATUS_FILL["COM AVISOS"]

    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        wb.save(output)
    except PermissionError as exc:
        raise PermissionError(f"Não foi possível gravar {output} (arquivo aberto no Excel?)") from exc
    log.info("Relatório gravado em %s", output)
    return output
