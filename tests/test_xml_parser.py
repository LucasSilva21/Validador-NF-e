from datetime import date
from decimal import Decimal

import pytest

from nfe_validator.exceptions import FileReadError, ParseError, UnsupportedDocumentError
from nfe_validator.parsers import parse_xml


def test_parse_nfe(samples):
    inv = parse_xml(samples["nfe_valida.xml"])
    assert inv.tipo == "NF-e" and inv.formato == "xml"
    assert inv.numero == "1001" and inv.data_emissao == date(2026, 3, 10)
    assert inv.emitente_uf == "SP" and inv.tipo_operacao == "1"
    assert inv.valor_total == Decimal("310.00")
    assert [i.cfop for i in inv.itens] == ["5102", "5102"]
    assert inv.itens[0].valor_total == Decimal("150.00")
    assert len(inv.chave) == 44


def test_parse_nfse_converte_aliquota_para_percentual(samples):
    inv = parse_xml(samples["nfse_valida.xml"])
    assert inv.tipo == "NFS-e"
    assert inv.iss_aliquota == Decimal("5.00")
    assert inv.iss_valor == Decimal("250.00")
    assert inv.valor_produtos == Decimal("5000.00")


def test_xml_malformado(samples):
    with pytest.raises(ParseError):
        parse_xml(samples["xml_malformado.xml"])


def test_xml_nao_fiscal(samples):
    with pytest.raises(UnsupportedDocumentError):
        parse_xml(samples["xml_nao_fiscal.xml"])


def test_xml_vazio_e_inexistente(tmp_path):
    empty = tmp_path / "vazio.xml"
    empty.write_text("")
    with pytest.raises(FileReadError):
        parse_xml(empty)
    with pytest.raises(FileReadError):
        parse_xml(tmp_path / "nao_existe.xml")


def test_xml_rejeita_entidades_maliciosas(tmp_path):
    evil = tmp_path / "evil.xml"
    evil.write_text('<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;">]><x>&b;</x>')
    with pytest.raises(ParseError):
        parse_xml(evil)


def test_valor_numerico_invalido(factory, tmp_path):
    f = tmp_path / "n.xml"
    f.write_text(factory.nfe_xml(total_override="abc"), encoding="utf-8")
    with pytest.raises(ParseError):
        parse_xml(f)
