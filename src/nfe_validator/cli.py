"""Interface de linha de comando (argparse).

Códigos de saída: 0 = tudo válido, 1 = há notas inválidas/falhas, 2 = uso incorreto/erro fatal.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from . import __version__
from .logging_config import setup_logging
from .processor import process_all
from .report import write_report

log = logging.getLogger("nfe_validator.cli")


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("paths", nargs="+", type=Path, help="arquivos .xml/.pdf ou pastas")
    common.add_argument("-v", "--verbose", action="count", default=0, help="mais detalhes (-vv = debug)")
    common.add_argument("-q", "--quiet", action="store_true", help="mostra apenas erros")
    common.add_argument("--log-file", type=Path, help="grava log completo (DEBUG) neste arquivo")

    parser = argparse.ArgumentParser(
        prog="nfe-validator",
        description="Valida e extrai dados de NF-e e NFS-e (XML/PDF).",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    val = sub.add_parser("validate", parents=[common], help="valida notas e gera relatório Excel")
    val.add_argument("-o", "--output", type=Path, default=Path("relatorio_notas.xlsx"), help="arquivo .xlsx de saída")
    val.add_argument("--strict", action="store_true", help="trata avisos como falha (exit code 1)")

    ext = sub.add_parser("extract", parents=[common], help="extrai dados e imprime/grava JSON")
    ext.add_argument("-o", "--output", type=Path, help="arquivo .json de saída (padrão: stdout)")
    return parser


def _cmd_validate(args: argparse.Namespace) -> int:
    results = process_all(args.paths)
    if not results:
        log.error("Nenhum arquivo .xml/.pdf encontrado em %s", ", ".join(map(str, args.paths)))
        return 2
    output = write_report(results, args.output)

    bad = [r for r in results if r.status in ("INVÁLIDA", "FALHA NA LEITURA")]
    warned = [r for r in results if r.status == "COM AVISOS"]
    print(f"{len(results)} arquivo(s): {len(results) - len(bad) - len(warned)} válido(s), "
          f"{len(warned)} com avisos, {len(bad)} com problemas")
    print(f"Relatório: {output.resolve()}")
    return 1 if bad or (args.strict and warned) else 0


def _cmd_extract(args: argparse.Namespace) -> int:
    results = process_all(args.paths)
    if not results:
        log.error("Nenhum arquivo .xml/.pdf encontrado")
        return 2
    payload = [
        {"arquivo": str(r.source), "status": r.status, "erro": r.error,
         "nota": r.invoice.to_dict() if r.invoice else None}
        for r in results
    ]
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
        print(f"JSON gravado em {args.output.resolve()}")
    else:
        print(text)
    return 1 if any(r.error for r in results) else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging(-1 if args.quiet else args.verbose, args.log_file)
    handler = {"validate": _cmd_validate, "extract": _cmd_extract}[args.command]
    try:
        return handler(args)
    except KeyboardInterrupt:
        print("Interrompido pelo usuário", file=sys.stderr)
        return 130
    except OSError as exc:
        log.error("Erro de E/S: %s", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
