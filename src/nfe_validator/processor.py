"""Orquestra leitura + validação de vários arquivos, isolando falhas."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable

from .exceptions import FileReadError, NFeError
from .models import FileResult, Invoice
from .parsers import parse_pdf, parse_xml
from .rules import validate_invoice

log = logging.getLogger(__name__)

SUPPORTED = {".xml": parse_xml, ".pdf": parse_pdf}


def collect_files(paths: Iterable[Path]) -> list[Path]:
    """Expande arquivos e pastas (recursivo) em uma lista ordenada de XML/PDF."""
    found: list[Path] = []
    for path in paths:
        if path.is_dir():
            found.extend(p for p in sorted(path.rglob("*")) if p.suffix.lower() in SUPPORTED)
        elif path.exists():
            found.append(path)
        else:
            log.error("Caminho não encontrado: %s", path)
            found.append(path)  # vira FileResult com erro, em vez de sumir em silêncio
    return found


def read_invoice(path: Path) -> Invoice:
    """Lê um arquivo e devolve a nota; lança NFeError em caso de problema."""
    parser = SUPPORTED.get(path.suffix.lower())
    if parser is None:
        raise FileReadError(f"Extensão não suportada: {path.suffix or '(nenhuma)'}")
    if not path.is_file():
        raise FileReadError(f"Arquivo não encontrado: {path}")
    return parser(path)


def process_file(path: Path) -> FileResult:
    """Processa um arquivo. Nunca lança NFeError: a falha vai em ``result.error``."""
    log.info("Processando %s", path)
    try:
        invoice = read_invoice(path)
    except NFeError as exc:
        log.error("%s: %s", path.name, exc)
        return FileResult(source=path, error=str(exc))
    except Exception as exc:  # noqa: BLE001 - um arquivo ruim não derruba o lote
        log.exception("Erro inesperado em %s", path)
        return FileResult(source=path, error=f"Erro inesperado: {exc!r}")

    issues = validate_invoice(invoice)
    result = FileResult(source=path, invoice=invoice, issues=issues)
    log.info("%s: %s (%d erro(s), %d aviso(s))", path.name, result.status, len(result.errors), len(result.warnings))
    return result


def process_all(paths: Iterable[Path]) -> list[FileResult]:
    return [process_file(p) for p in collect_files(paths)]
