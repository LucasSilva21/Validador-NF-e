"""Funções puras de validação de documentos fiscais brasileiros.

Todas as funções aceitam entrada "suja" (com pontuação/espaços) e nunca lançam
exceção: retornam ``False`` quando o valor é inválido.

O CNPJ alfanumérico (em vigor a partir de julho/2026) é suportado: cada
caractere vale ``ord(c) - 48``, o que mantém o resultado idêntico ao cálculo
clássico para CNPJs numéricos.
"""

from __future__ import annotations

import re

_CNPJ_RE = re.compile(r"^[0-9A-Z]{12}[0-9]{2}$")
_CNPJ_WEIGHTS_1 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_CNPJ_WEIGHTS_2 = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)

# Subconjunto dos CFOPs mais comuns (código -> descrição).
# A tabela oficial do CONFAZ tem centenas de entradas; aqui ficam as usuais.
CFOP_COMUNS: dict[str, str] = {
    "1102": "Compra para comercialização (dentro do estado)",
    "1202": "Devolução de venda de mercadoria (dentro do estado)",
    "1403": "Compra para comercialização com ST",
    "1556": "Compra de material para uso ou consumo",
    "2102": "Compra para comercialização (fora do estado)",
    "2202": "Devolução de venda de mercadoria (fora do estado)",
    "3102": "Compra para comercialização (exterior)",
    "5101": "Venda de produção do estabelecimento (dentro do estado)",
    "5102": "Venda de mercadoria adquirida de terceiros (dentro do estado)",
    "5103": "Venda de produção do estabelecimento, fora do estabelecimento",
    "5124": "Industrialização efetuada para outra empresa",
    "5202": "Devolução de compra para comercialização (dentro do estado)",
    "5405": "Venda de mercadoria com ST (dentro do estado)",
    "5551": "Venda de bem do ativo imobilizado",
    "5556": "Devolução de compra de material de uso ou consumo",
    "5910": "Remessa em bonificação, doação ou brinde",
    "5911": "Remessa de amostra grátis",
    "5915": "Remessa para conserto ou reparo",
    "5949": "Outra saída de mercadoria não especificada",
    "6101": "Venda de produção do estabelecimento (fora do estado)",
    "6102": "Venda de mercadoria adquirida de terceiros (fora do estado)",
    "6108": "Venda a não contribuinte (fora do estado)",
    "6404": "Venda de mercadoria com ST (fora do estado)",
    "6949": "Outra saída de mercadoria não especificada (fora do estado)",
    "7101": "Venda de produção do estabelecimento (exterior)",
    "7102": "Venda de mercadoria adquirida de terceiros (exterior)",
}


def only_digits(value: str | None) -> str:
    """Remove tudo que não for dígito."""
    return re.sub(r"\D", "", value or "")


def normalize_cnpj(value: str | None) -> str:
    """Remove pontuação do CNPJ e põe letras em maiúsculo."""
    return re.sub(r"[.\-/\s]", "", value or "").upper()


def cnpj_check_digits(base12: str) -> str:
    """Calcula os 2 dígitos verificadores de uma base de 12 caracteres."""
    base = normalize_cnpj(base12)
    if len(base) != 12:
        raise ValueError("A base do CNPJ deve ter 12 caracteres")
    values = [ord(c) - 48 for c in base]
    d1 = _mod11(sum(v * w for v, w in zip(values, _CNPJ_WEIGHTS_1)))
    values.append(d1)
    d2 = _mod11(sum(v * w for v, w in zip(values, _CNPJ_WEIGHTS_2)))
    return f"{d1}{d2}"


def _mod11(total: int) -> int:
    rest = total % 11
    return 0 if rest < 2 else 11 - rest


def is_valid_cnpj(value: str | None) -> bool:
    cnpj = normalize_cnpj(value)
    if not _CNPJ_RE.match(cnpj):
        return False
    if len(set(cnpj)) == 1:  # 00000000000000, 11111111111111...
        return False
    return cnpj[12:] == cnpj_check_digits(cnpj[:12])


def is_valid_cpf(value: str | None) -> bool:
    cpf = only_digits(value)
    if len(cpf) != 11 or len(set(cpf)) == 1:
        return False
    for size in (9, 10):
        total = sum(int(d) * w for d, w in zip(cpf[:size], range(size + 1, 1, -1)))
        digit = (total * 10 % 11) % 10
        if digit != int(cpf[size]):
            return False
    return True


def is_valid_cfop(value: str | None) -> bool:
    """CFOP estruturalmente válido: 4 dígitos, iniciando em 1,2,3,5,6 ou 7."""
    cfop = (value or "").strip()
    return bool(re.fullmatch(r"[123567]\d{3}", cfop))


def cfop_description(value: str | None) -> str | None:
    return CFOP_COMUNS.get((value or "").strip())


def access_key_check_digit(key43: str) -> str:
    """Dígito verificador (módulo 11, pesos 2-9) da chave de acesso."""
    total = 0
    weight = 2
    for char in reversed(key43):
        total += (ord(char) - 48) * weight
        weight = 2 if weight == 9 else weight + 1
    return str(_mod11(total))


def is_valid_access_key(value: str | None) -> bool:
    key = re.sub(r"\s", "", value or "").upper()
    if not re.fullmatch(r"[0-9A-Z]{43}[0-9]", key):
        return False
    return key[43] == access_key_check_digit(key[:43])
