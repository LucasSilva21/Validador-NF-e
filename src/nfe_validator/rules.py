"""Regras de validação de negócio aplicadas a um :class:`Invoice`."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .models import NFE, NFSE, Invoice, Issue, Severity
from .validators import (
    cfop_description,
    is_valid_access_key,
    is_valid_cfop,
    is_valid_cnpj,
    is_valid_cpf,
    normalize_cnpj,
    only_digits,
)

TOLERANCE = Decimal("0.01")
ZERO = Decimal("0")


def _z(value: Decimal | None) -> Decimal:
    return value if value is not None else ZERO


def _cents(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _err(code: str, field: str, message: str) -> Issue:
    return Issue(Severity.ERROR, code, field, message)


def _warn(code: str, field: str, message: str) -> Issue:
    return Issue(Severity.WARNING, code, field, message)


def validate_invoice(invoice: Invoice, today: date | None = None) -> list[Issue]:
    """Executa todas as regras e devolve a lista de problemas encontrados."""
    today = today or date.today()
    issues: list[Issue] = []

    _check_required(invoice, issues)
    _check_parties(invoice, issues)
    _check_date(invoice, today, issues)

    if invoice.tipo == NFE:
        _check_access_key(invoice, issues)
        _check_nfe_items(invoice, issues)
        _check_nfe_totals(invoice, issues)
    elif invoice.tipo == NFSE:
        _check_nfse_totals(invoice, issues)
    return issues


def _check_required(inv: Invoice, issues: list[Issue]) -> None:
    required = {
        "numero": inv.numero,
        "data_emissao": inv.data_emissao,
        "emitente_doc": inv.emitente_doc,
        "emitente_nome": inv.emitente_nome,
        "valor_total": inv.valor_total,
    }
    for name, value in required.items():
        if value in (None, ""):
            issues.append(_err("CAMPO_OBRIGATORIO", name, f"Campo obrigatório ausente: {name}"))


def _check_parties(inv: Invoice, issues: list[Issue]) -> None:
    if inv.emitente_doc and not is_valid_cnpj(inv.emitente_doc):
        issues.append(_err("CNPJ_EMITENTE_INVALIDO", "emitente_doc", f"CNPJ do emitente inválido: {inv.emitente_doc}"))

    doc = inv.destinatario_doc
    if not doc:
        issues.append(_warn("DESTINATARIO_AUSENTE", "destinatario_doc", "Documento do destinatário/tomador não informado"))
    elif len(normalize_cnpj(doc)) == 11:  # 11 caracteres = CPF
        if not is_valid_cpf(doc):
            issues.append(_err("CPF_DESTINATARIO_INVALIDO", "destinatario_doc", f"CPF do destinatário inválido: {doc}"))
    elif not is_valid_cnpj(doc):
        issues.append(_err("CNPJ_DESTINATARIO_INVALIDO", "destinatario_doc", f"CNPJ do destinatário inválido: {doc}"))


def _check_date(inv: Invoice, today: date, issues: list[Issue]) -> None:
    if inv.data_emissao and inv.data_emissao > today:
        issues.append(_err("DATA_FUTURA", "data_emissao", f"Data de emissão no futuro: {inv.data_emissao:%d/%m/%Y}"))


def _check_access_key(inv: Invoice, issues: list[Issue]) -> None:
    if not inv.chave:
        issues.append(_warn("CHAVE_AUSENTE", "chave", "Chave de acesso não encontrada"))
        return
    if not is_valid_access_key(inv.chave):
        issues.append(_err("CHAVE_INVALIDA", "chave", "Chave de acesso inválida (tamanho ou dígito verificador)"))
        return
    key = inv.chave.upper()
    if inv.emitente_doc and normalize_cnpj(inv.emitente_doc) != key[6:20]:
        issues.append(_err("CHAVE_CNPJ_DIVERGENTE", "chave", "CNPJ embutido na chave difere do CNPJ do emitente"))
    if inv.numero and inv.numero.isdigit() and int(inv.numero) != int(key[25:34]):
        issues.append(_err("CHAVE_NUMERO_DIVERGENTE", "chave", "Número da NF-e embutido na chave difere do número informado"))
    if inv.data_emissao and f"{inv.data_emissao:%y%m}" != key[2:6]:
        issues.append(_err("CHAVE_DATA_DIVERGENTE", "chave", "Ano/mês embutido na chave difere da data de emissão"))


def _check_nfe_items(inv: Invoice, issues: list[Issue]) -> None:
    if not inv.itens:
        issues.append(_err("SEM_ITENS", "itens", "NF-e sem itens"))
        return

    same_uf = (
        inv.emitente_uf == inv.destinatario_uf if inv.emitente_uf and inv.destinatario_uf else None
    )
    for n, item in enumerate(inv.itens, start=1):
        field = f"itens[{n}].cfop"
        if not is_valid_cfop(item.cfop):
            issues.append(_err("CFOP_INVALIDO", field, f"Item {n}: CFOP inválido: {item.cfop!r}"))
            continue
        first = item.cfop[0]
        if cfop_description(item.cfop) is None:
            issues.append(_warn("CFOP_DESCONHECIDO", field, f"Item {n}: CFOP {item.cfop} fora da tabela de referência"))
        if inv.tipo_operacao == "1" and first in "123":
            issues.append(_err("CFOP_DIRECAO", field, f"Item {n}: CFOP {item.cfop} é de entrada, mas a nota é de saída"))
        elif inv.tipo_operacao == "0" and first in "567":
            issues.append(_err("CFOP_DIRECAO", field, f"Item {n}: CFOP {item.cfop} é de saída, mas a nota é de entrada"))
        elif same_uf is not None and first in "56" and inv.tipo_operacao != "0":
            if first == "5" and not same_uf:
                issues.append(_err("CFOP_UF", field, f"Item {n}: CFOP {item.cfop} (dentro do estado) com UFs diferentes"))
            if first == "6" and same_uf:
                issues.append(_err("CFOP_UF", field, f"Item {n}: CFOP {item.cfop} (fora do estado) com mesma UF"))

        if None not in (item.quantidade, item.valor_unitario, item.valor_total):
            expected = _cents(item.quantidade * item.valor_unitario)
            if abs(expected - item.valor_total) > TOLERANCE:
                issues.append(
                    _err("ITEM_TOTAL_DIVERGENTE", f"itens[{n}].valor_total",
                         f"Item {n}: qtd × unitário = {expected}, mas valor do item é {item.valor_total}")
                )


def _check_nfe_totals(inv: Invoice, issues: list[Issue]) -> None:
    items_sum = sum((_z(i.valor_total) for i in inv.itens), ZERO)
    if inv.itens and inv.valor_produtos is not None and abs(items_sum - inv.valor_produtos) > TOLERANCE:
        issues.append(
            _err("TOTAL_PRODUTOS_DIVERGENTE", "valor_produtos",
                 f"Soma dos itens ({items_sum}) difere de vProd ({inv.valor_produtos})")
        )
    if inv.valor_produtos is None or inv.valor_total is None:
        return
    expected = (
        inv.valor_produtos - _z(inv.valor_desconto) + _z(inv.valor_frete) + _z(inv.valor_seguro)
        + _z(inv.valor_outras) + _z(inv.valor_st) + _z(inv.valor_ipi)
    )
    if abs(expected - inv.valor_total) > TOLERANCE:
        issues.append(
            _err("TOTAL_NOTA_DIVERGENTE", "valor_total",
                 f"Total esperado {expected} difere do total da nota {inv.valor_total}")
        )


def _check_nfse_totals(inv: Invoice, issues: list[Issue]) -> None:
    if inv.valor_produtos is None:
        issues.append(_err("CAMPO_OBRIGATORIO", "valor_servicos", "Campo obrigatório ausente: valor_servicos"))
        return

    expected_base = inv.valor_produtos - _z(inv.valor_deducoes) - _z(inv.valor_desconto)
    if inv.iss_base is not None and abs(expected_base - inv.iss_base) > TOLERANCE:
        issues.append(
            _err("BASE_ISS_DIVERGENTE", "iss_base",
                 f"Base de cálculo esperada {expected_base}, informada {inv.iss_base}")
        )

    if inv.iss_base is not None and inv.iss_aliquota is not None and inv.iss_valor is not None:
        expected_iss = _cents(inv.iss_base * inv.iss_aliquota / 100)
        if abs(expected_iss - inv.iss_valor) > TOLERANCE:
            issues.append(
                _err("ISS_DIVERGENTE", "iss_valor",
                     f"ISS esperado {expected_iss} (base × alíquota), informado {inv.iss_valor}")
            )

    if inv.valor_total is not None:
        expected_net = (
            inv.valor_produtos - _z(inv.valor_desconto) - _z(inv.valor_retencoes)
            - (_z(inv.iss_valor) if inv.iss_retido else ZERO)
        )
        if abs(expected_net - inv.valor_total) > TOLERANCE:
            issues.append(
                _err("TOTAL_NOTA_DIVERGENTE", "valor_total",
                     f"Valor líquido esperado {expected_net}, informado {inv.valor_total}")
            )
