"""Configuração central de logging."""

from __future__ import annotations

import logging
from pathlib import Path

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def setup_logging(verbosity: int = 0, log_file: Path | None = None) -> None:
    """Configura o logger raiz do pacote.

    verbosity: -1 = só erros, 0 = avisos, 1 = info, 2+ = debug.
    O console (stderr) recebe o nível escolhido; o arquivo, se informado,
    sempre recebe DEBUG para auditoria.
    """
    levels = {-1: logging.ERROR, 0: logging.WARNING, 1: logging.INFO}
    console_level = levels.get(verbosity, logging.DEBUG if verbosity > 1 else logging.ERROR)

    logger = logging.getLogger("nfe_validator")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()
    logger.propagate = False

    console = logging.StreamHandler()
    console.setLevel(console_level)
    console.setFormatter(logging.Formatter("%(levelname)-8s %(message)s"))
    logger.addHandler(console)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
        logger.addHandler(file_handler)
