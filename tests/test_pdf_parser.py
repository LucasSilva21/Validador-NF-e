from datetime import date
from decimal import Decimal

import pytest

from nfe_validator.exceptions import ParseError, UnsupportedDocumentError
from nfe_validator.parsers import parse_pdf
from nfe_validator.parsers.pdf_parser import parse_br_decimal


@pytest.mark.parametrize("raw,expected", [
    ("1.234,56", Decimal("1234.56")), ("R$ 8.000,00", Decimal("8000.00")),
    ("5,00%", Decimal("5.00")), ("0,5", Decimal("0.5")), (None, None),
])
def test_parse_br_decimal(raw, expected):
    assert parse_br_decimal(raw) == expected


def test_parse_br_decimal_invalido():
    with pytest.raises(ParseError):
        parse_br_decimal("abc")


def test_parse_danfe(samples):
    inv = parse_pdf(samples["danfe_valida.pdf"])
    assert inv.tipo == "NF-e" and inv.formato == "pdf"
    assert inv.numero == "2002" and inv.data_emissao == date(2026, 5, 15)
    assert len(inv.chave) == 44
    assert [i.cfop for i in inv.itens] == ["5102", "5102"]
    assert inv.valor_produtos == Decimal("1149.00")
    assert inv.valor_total == Decimal("1164.00")


def test_parse_nfse_pdf(samples):
    inv = parse_pdf(samples["nfse_valida.pdf"])
    assert inv.tipo == "NFS-e"
    assert inv.iss_aliquota == Decimal("5.00") and inv.iss_valor == Decimal("400.00")
    assert inv.iss_retido is False


def test_pdf_corrompido(samples):
    with pytest.raises(ParseError):
        parse_pdf(samples["pdf_corrompido.pdf"])


def test_pdf_nao_fiscal(tmp_path, factory):
    f = tmp_path / "carta.pdf"
    factory.write_pdf(f, ["Carta qualquer", "Sem nenhuma nota fiscal aqui"])
    with pytest.raises(UnsupportedDocumentError):
        parse_pdf(f)
