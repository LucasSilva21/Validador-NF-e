import pytest

from nfe_validator.validators import (
    access_key_check_digit, cfop_description, cnpj_check_digits, is_valid_access_key,
    is_valid_cfop, is_valid_cnpj, is_valid_cpf,
)


@pytest.mark.parametrize("cnpj", ["11.222.333/0001-81", "11222333000181", "  11.222.333/0001-81 "])
def test_cnpj_valido(cnpj):
    assert is_valid_cnpj(cnpj)


@pytest.mark.parametrize("cnpj", [
    "11.222.333/0001-82", "00000000000000", "11111111111111", "123", "", None, "abcdefghijklmn",
])
def test_cnpj_invalido(cnpj):
    assert not is_valid_cnpj(cnpj)


def test_cnpj_alfanumerico_roundtrip():
    base = "12ABC34501DE"
    cnpj = base + cnpj_check_digits(base)
    assert is_valid_cnpj(cnpj)
    assert is_valid_cnpj(cnpj.lower())  # normaliza caixa
    assert not is_valid_cnpj(base + "00")


@pytest.mark.parametrize("cpf,expected", [
    ("529.982.247-25", True), ("52998224725", True), ("111.111.111-11", False),
    ("123.456.789-00", False), ("1234", False), (None, False),
])
def test_cpf(cpf, expected):
    assert is_valid_cpf(cpf) is expected


@pytest.mark.parametrize("cfop,expected", [
    ("5102", True), ("6949", True), ("1102", True), ("9999", False), ("4102", False),
    ("510", False), ("51022", False), ("abcd", False), ("", False), (None, False),
])
def test_cfop_estrutura(cfop, expected):
    assert is_valid_cfop(cfop) is expected


def test_cfop_descricao():
    assert "Venda" in cfop_description("5102")
    assert cfop_description("5999") is None


def test_chave_acesso(factory):
    key = factory.make_key("35", "2603", factory.EMIT, 1, 1001)
    assert len(key) == 44 and is_valid_access_key(key)
    spaced = " ".join(key[i:i + 4] for i in range(0, 44, 4))
    assert is_valid_access_key(spaced)
    wrong_dv = key[:-1] + str((int(key[-1]) + 1) % 10)
    assert not is_valid_access_key(wrong_dv)
    assert not is_valid_access_key(key[:-1])
    assert access_key_check_digit(key[:43]) == key[-1]
