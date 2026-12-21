from datetime import date
from decimal import Decimal

import pytest

from nfe_validator.parsers import parse_xml
from nfe_validator.rules import validate_invoice

TODAY = date(2026, 12, 21)


def codes(path):
    return {i.code for i in validate_invoice(parse_xml(path), today=TODAY)}


def test_notas_validas_sem_problemas(samples):
    for name in ("nfe_valida.xml", "nfse_valida.xml", "nfe_cpf_destinatario_valido.xml"):
        assert validate_invoice(parse_xml(samples[name]), today=TODAY) == [], name


@pytest.mark.parametrize("file,expected", [
    ("nfe_cnpj_emitente_invalido.xml", "CNPJ_EMITENTE_INVALIDO"),
    ("nfe_cpf_destinatario_invalido.xml", "CPF_DESTINATARIO_INVALIDO"),
    ("nfe_total_divergente.xml", "TOTAL_NOTA_DIVERGENTE"),
    ("nfe_soma_itens_divergente.xml", "TOTAL_PRODUTOS_DIVERGENTE"),
    ("nfe_cfop_invalido.xml", "CFOP_INVALIDO"),
    ("nfe_cfop_uf_incoerente.xml", "CFOP_UF"),
    ("nfe_chave_invalida.xml", "CHAVE_INVALIDA"),
    ("nfe_data_futura.xml", "DATA_FUTURA"),
    ("nfse_iss_divergente.xml", "ISS_DIVERGENTE"),
    ("nfse_cnpj_prestador_invalido.xml", "CNPJ_EMITENTE_INVALIDO"),
])
def test_regra_detecta_problema(samples, file, expected):
    assert expected in codes(samples[file])


def test_cfop_de_entrada_em_nota_de_saida(factory, tmp_path):
    f = tmp_path / "n.xml"
    f.write_text(factory.nfe_xml(cfop="1102"), encoding="utf-8")
    assert "CFOP_DIRECAO" in codes(f)


def test_cfop_fora_da_tabela_gera_aviso(factory, tmp_path):
    f = tmp_path / "n.xml"
    f.write_text(factory.nfe_xml(cfop="5933"), encoding="utf-8")
    issues = validate_invoice(parse_xml(f), today=TODAY)
    assert {i.code for i in issues} == {"CFOP_DESCONHECIDO"}
    assert issues[0].severity.value == "AVISO"


def test_tolerancia_de_um_centavo(factory, tmp_path):
    f = tmp_path / "n.xml"
    f.write_text(factory.nfe_xml(total_override="310.01"), encoding="utf-8")
    assert codes(f) == set()
    f.write_text(factory.nfe_xml(total_override="310.02"), encoding="utf-8")
    assert codes(f) == {"TOTAL_NOTA_DIVERGENTE"}


def test_campos_obrigatorios(samples):
    inv = parse_xml(samples["nfe_valida.xml"])
    inv.numero = None
    inv.emitente_nome = ""
    found = {(i.code, i.field) for i in validate_invoice(inv, today=TODAY)}
    assert ("CAMPO_OBRIGATORIO", "numero") in found
    assert ("CAMPO_OBRIGATORIO", "emitente_nome") in found


def test_chave_com_cnpj_divergente(factory, tmp_path):
    other = factory.make_cnpj("999888770001")
    key = factory.make_key("35", "2603", other, 1, 1001)
    f = tmp_path / "n.xml"
    f.write_text(factory.nfe_xml(key_override=key), encoding="utf-8")
    assert "CHAVE_CNPJ_DIVERGENTE" in codes(f)


def test_nfse_iss_retido_reduz_liquido(factory, tmp_path):
    f = tmp_path / "s.xml"
    f.write_text(factory.nfse_xml(retido="1"), encoding="utf-8")  # liquido calculado = 5000 - 250
    assert codes(f) == set()
    f.write_text(factory.nfse_xml(retido="1", liquido="5000.00"), encoding="utf-8")
    assert codes(f) == {"TOTAL_NOTA_DIVERGENTE"}


def test_pdf_total_divergente(samples):
    from nfe_validator.parsers import parse_pdf
    assert "TOTAL_NOTA_DIVERGENTE" in {i.code for i in validate_invoice(parse_pdf(samples["danfe_total_divergente.pdf"]), today=TODAY)}
