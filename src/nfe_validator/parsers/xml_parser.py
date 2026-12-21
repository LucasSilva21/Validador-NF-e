"""Leitura de NF-e (layout SEFAZ 4.00) e NFS-e (padrão ABRASF) em XML."""

from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.etree import ElementTree as ET

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException

from ..exceptions import FileReadError, ParseError, UnsupportedDocumentError
from ..models import NFE, NFSE, Invoice, Item

log = logging.getLogger(__name__)


def _strip_namespaces(root: ET.Element) -> None:
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]


def _text(node: ET.Element | None, path: str) -> str | None:
    if node is None:
        return None
    found = node.find(path)
    if found is None or found.text is None:
        return None
    return found.text.strip() or None


def _dec(node: ET.Element | None, path: str) -> Decimal | None:
    raw = _text(node, path)
    if raw is None:
        return None
    try:
        return Decimal(raw)
    except InvalidOperation:
        raise ParseError(f"Valor numérico inválido em <{path}>: {raw!r}") from None


def _date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        raise ParseError(f"Data inválida: {raw!r}") from None


def parse_xml(path: Path) -> Invoice:
    """Lê um XML de nota fiscal e devolve um :class:`Invoice`."""
    try:
        content = path.read_bytes()
    except OSError as exc:
        raise FileReadError(f"Não foi possível ler {path}: {exc}") from exc
    if not content.strip():
        raise FileReadError(f"Arquivo vazio: {path}")

    try:
        root = SafeET.fromstring(content)
    except ET.ParseError as exc:
        raise ParseError(f"XML malformado: {exc}") from exc
    except DefusedXmlException as exc:
        raise ParseError(f"XML rejeitado por segurança: {exc}") from exc

    _strip_namespaces(root)

    inf_nfe = root if root.tag == "infNFe" else root.find(".//infNFe")
    if inf_nfe is not None:
        log.debug("%s: detectada NF-e", path.name)
        return _parse_nfe(inf_nfe, path)

    inf_nfse = root if root.tag == "InfNfse" else root.find(".//InfNfse")
    if inf_nfse is not None:
        log.debug("%s: detectada NFS-e (ABRASF)", path.name)
        return _parse_nfse(inf_nfse, path)

    raise UnsupportedDocumentError(
        f"XML não reconhecido como NF-e nem NFS-e (raiz <{root.tag}>)"
    )


def _parse_nfe(inf: ET.Element, path: Path) -> Invoice:
    key = (inf.get("Id") or "").removeprefix("NFe") or None
    ide, emit, dest, tot = inf.find("ide"), inf.find("emit"), inf.find("dest"), inf.find("total/ICMSTot")

    invoice = Invoice(
        tipo=NFE,
        formato="xml",
        source=path,
        numero=_text(ide, "nNF"),
        serie=_text(ide, "serie"),
        chave=key,
        data_emissao=_date(_text(ide, "dhEmi") or _text(ide, "dEmi")),
        tipo_operacao=_text(ide, "tpNF"),
        emitente_doc=_text(emit, "CNPJ") or _text(emit, "CPF"),
        emitente_nome=_text(emit, "xNome"),
        emitente_uf=_text(emit, "enderEmit/UF"),
        destinatario_doc=_text(dest, "CNPJ") or _text(dest, "CPF"),
        destinatario_nome=_text(dest, "xNome"),
        destinatario_uf=_text(dest, "enderDest/UF"),
        valor_produtos=_dec(tot, "vProd"),
        valor_desconto=_dec(tot, "vDesc"),
        valor_frete=_dec(tot, "vFrete"),
        valor_seguro=_dec(tot, "vSeg"),
        valor_outras=_dec(tot, "vOutro"),
        valor_st=_dec(tot, "vST"),
        valor_ipi=_dec(tot, "vIPI"),
        valor_total=_dec(tot, "vNF"),
    )
    for det in inf.findall("det"):
        prod = det.find("prod")
        invoice.itens.append(
            Item(
                descricao=_text(prod, "xProd") or "",
                cfop=_text(prod, "CFOP"),
                quantidade=_dec(prod, "qCom"),
                valor_unitario=_dec(prod, "vUnCom"),
                valor_total=_dec(prod, "vProd"),
            )
        )
    return invoice


def _parse_nfse(inf: ET.Element, path: Path) -> Invoice:
    prest = inf.find("PrestadorServico")
    tomador = inf.find("TomadorServico")
    valores = inf.find("Servico/Valores")

    aliquota = _dec(valores, "Aliquota")
    if aliquota is not None and aliquota < 1:  # ABRASF usa fração (0.05 = 5%)
        aliquota *= 100

    retencoes = [
        _dec(valores, tag) or Decimal("0")
        for tag in ("ValorPis", "ValorCofins", "ValorInss", "ValorIr", "ValorCsll", "OutrasRetencoes")
    ]
    descontos = (_dec(valores, "DescontoIncondicionado") or Decimal("0")) + (
        _dec(valores, "DescontoCondicionado") or Decimal("0")
    )

    return Invoice(
        tipo=NFSE,
        formato="xml",
        source=path,
        numero=_text(inf, "Numero"),
        chave=_text(inf, "CodigoVerificacao"),
        data_emissao=_date(_text(inf, "DataEmissao")),
        emitente_doc=_text(prest, "IdentificacaoPrestador/CpfCnpj/Cnpj")
        or _text(prest, "IdentificacaoPrestador/Cnpj"),
        emitente_nome=_text(prest, "RazaoSocial"),
        emitente_uf=_text(prest, "Endereco/Uf"),
        destinatario_doc=_text(tomador, "IdentificacaoTomador/CpfCnpj/Cnpj")
        or _text(tomador, "IdentificacaoTomador/CpfCnpj/Cpf"),
        destinatario_nome=_text(tomador, "RazaoSocial"),
        destinatario_uf=_text(tomador, "Endereco/Uf"),
        valor_produtos=_dec(valores, "ValorServicos"),
        valor_desconto=descontos,
        valor_deducoes=_dec(valores, "ValorDeducoes"),
        valor_retencoes=sum(retencoes, Decimal("0")),
        iss_base=_dec(valores, "BaseCalculo"),
        iss_aliquota=aliquota,
        iss_valor=_dec(valores, "ValorIss"),
        iss_retido=_text(valores, "IssRetido") == "1",
        valor_total=_dec(valores, "ValorLiquidoNfse"),
    )
