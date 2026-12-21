"""Fixtures: gera as notas fictícias em uma pasta temporária para cada sessão."""

import importlib.util
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "generate_samples.py"


@pytest.fixture(scope="session")
def factory():
    spec = importlib.util.spec_from_file_location("generate_samples", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def samples(factory, tmp_path_factory) -> dict[str, Path]:
    return factory.generate(tmp_path_factory.mktemp("samples"))
