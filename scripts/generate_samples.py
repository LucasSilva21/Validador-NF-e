"""Gera notas fiscais FICTÍCIAS (XML e PDF) para demonstração e testes.

Todos os CNPJs/CPFs são gerados com dígitos verificadores válidos, mas
pertencem a empresas inexistentes. Uso:

    python scripts/generate_samples.py [pasta_de_saida]
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nfe_validator.validators import access_key_check_digit, cnpj_check_digits  # noqa: E402


def make_cnpj(base12: str) -> str:
    return base12 + cnpj_check_digits(base12)


EMIT = make_cnpj("112223330001")  # 11222333000181
DEST = make_cnpj("445556660001")
PREST = make_cnpj("778889990001")
TOMADOR = make_cnpj("123450000001")
VALID_CPF = "52998224725"


def make_key(uf: str, aamm: str, cnpj: str, serie: int, nnf: int, cnf: str = "87654321") -> str:
    base = f"{uf}{aamm}{cnpj}55{serie:03d}{nnf:09d}1{cnf}"
    return base + access_key_check_digit(base)


def money(v) -> str:
    return f"{Decimal(v):.2f}"


# --------------------------------------------------------------------- XML
def nfe_xml(
    *, numero=1001, data="2026-03-10", emit_cnpj=EMIT, dest_doc=DEST, emit_uf="SP", dest_uf="SP",
    cfop="5102", itens=((  "Parafuso sextavado M8", "100", "1.50"), ("Porca M8", "200", "0.75")),
    desconto="0.00", frete="10.00", total_override=None, vprod_override=None, key_override=None, tp_nf="1",
) -> str:
    key = key_override or make_key("35", data[2:4] + data[5:7], emit_cnpj, 1, numero)
    dets, soma = [], Decimal(0)
    for n, (desc, qtd, unit) in enumerate(itens, start=1):
        vprod = Decimal(qtd) * Decimal(unit)
        soma += vprod
        dets.append(
            f'<det nItem="{n}"><prod><cProd>{n:03d}</cProd><xProd>{desc}</xProd><CFOP>{cfop}</CFOP>'
            f"<qCom>{qtd}</qCom><vUnCom>{unit}</vUnCom><vProd>{money(vprod)}</vProd></prod></det>"
        )
    vnf = soma - Decimal(desconto) + Decimal(frete)
    vprod_tot = vprod_override if vprod_override is not None else money(soma)
    vnf_txt = total_override if total_override is not None else money(vnf)
    dest_tag = "CPF" if len(dest_doc) == 11 else "CNPJ"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">
  <NFe>
    <infNFe Id="NFe{key}" versao="4.00">
      <ide><cUF>35</cUF><natOp>Venda de mercadoria</natOp><mod>55</mod><serie>1</serie><nNF>{numero}</nNF>
        <dhEmi>{data}T10:30:00-03:00</dhEmi><tpNF>{tp_nf}</tpNF></ide>
      <emit><CNPJ>{emit_cnpj}</CNPJ><xNome>Ferragens Exemplo Ltda (FICTICIA)</xNome>
        <enderEmit><UF>{emit_uf}</UF></enderEmit></emit>
      <dest><{dest_tag}>{dest_doc}</{dest_tag}><xNome>Cliente Ficticio S.A.</xNome>
        <enderDest><UF>{dest_uf}</UF></enderDest></dest>
      {''.join(dets)}
      <total><ICMSTot><vProd>{vprod_tot}</vProd><vDesc>{money(desconto)}</vDesc><vFrete>{money(frete)}</vFrete>
        <vSeg>0.00</vSeg><vOutro>0.00</vOutro><vST>0.00</vST><vIPI>0.00</vIPI><vNF>{vnf_txt}</vNF></ICMSTot></total>
    </infNFe>
  </NFe>
</nfeProc>
"""


def nfse_xml(
    *, numero=57, data="2026-04-05", prest=PREST, tomador=TOMADOR, servicos="5000.00", deducoes="0.00",
    aliquota="0.05", iss=None, base=None, retido="2", liquido=None,
) -> str:
    base_v = Decimal(base) if base is not None else Decimal(servicos) - Decimal(deducoes)
    aliq = Decimal(aliquota)
    iss_v = Decimal(iss) if iss is not None else (base_v * aliq).quantize(Decimal("0.01"))
    liq = Decimal(liquido) if liquido is not None else (Decimal(servicos) - (iss_v if retido == "1" else 0))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CompNfse xmlns="http://www.abrasf.org.br/nfse.xsd">
  <Nfse><InfNfse>
    <Numero>{numero}</Numero><CodigoVerificacao>ABC123XYZ</CodigoVerificacao><DataEmissao>{data}T09:00:00</DataEmissao>
    <PrestadorServico>
      <IdentificacaoPrestador><CpfCnpj><Cnpj>{prest}</Cnpj></CpfCnpj></IdentificacaoPrestador>
      <RazaoSocial>Consultoria Exemplo ME (FICTICIA)</RazaoSocial><Endereco><Uf>SP</Uf></Endereco>
    </PrestadorServico>
    <TomadorServico>
      <IdentificacaoTomador><CpfCnpj><Cnpj>{tomador}</Cnpj></CpfCnpj></IdentificacaoTomador>
      <RazaoSocial>Tomador Ficticio Ltda</RazaoSocial><Endereco><Uf>SP</Uf></Endereco>
    </TomadorServico>
    <Servico><Valores>
      <ValorServicos>{servicos}</ValorServicos><ValorDeducoes>{deducoes}</ValorDeducoes>
      <IssRetido>{retido}</IssRetido><ValorIss>{money(iss_v)}</ValorIss>
      <BaseCalculo>{money(base_v)}</BaseCalculo><Aliquota>{aliquota}</Aliquota>
      <ValorLiquidoNfse>{money(liq)}</ValorLiquidoNfse>
    </Valores></Servico>
  </InfNfse></Nfse>
</CompNfse>
"""


# --------------------------------------------------------------------- PDF
def _br(v) -> str:
    return f"{Decimal(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def write_pdf(path: Path, lines: list[str]) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=A4)
    y = 800
    for i, line in enumerate(lines):
        c.setFont("Helvetica-Bold" if i == 0 else "Helvetica", 14 if i == 0 else 10)
        c.drawString(40, y, line)
        y -= 22 if i == 0 else 16
    c.save()


def danfe_pdf(path: Path, *, total_override=None, emit_cnpj=EMIT, numero=2002, data="15/05/2026") -> None:
    dd, mm, yy = data.split("/")
    key = make_key("35", yy[2:] + mm, EMIT, 1, numero)
    itens = [("Cabo de rede Cat6 (caixa)", "5102", "10", "89.90"), ("Conector RJ45 (pacote)", "5102", "20", "12.50")]
    soma = sum(Decimal(q) * Decimal(u) for _, _, q, u in itens)
    total = total_override or money(soma + Decimal("15.00"))
    lines = [
        "DANFE - Documento Auxiliar da NF-e (EXEMPLO FICTICIO)",
        f"Chave de Acesso: {' '.join(key[i:i + 4] for i in range(0, 44, 4))}",
        f"Número: {numero}", "Série: 1", f"Data de Emissão: {data}",
        "Emitente: Informatica Exemplo Ltda", f"CNPJ Emitente: {emit_cnpj}", "UF Emitente: SP",
        "Destinatário: Cliente Ficticio S.A.", f"CPF/CNPJ Destinatário: {DEST}", "UF Destinatário: SP",
        "Itens (nº descrição CFOP qtd unitário total):",
    ]
    for n, (d, cf, q, u) in enumerate(itens, start=1):
        lines.append(f"{n} {d} {cf} {_br(q)} {_br(u)} {_br(Decimal(q) * Decimal(u))}")
    lines += [
        f"Valor dos Produtos: R$ {_br(soma)}", "Desconto: R$ 0,00", "Frete: R$ 15,00", "Seguro: R$ 0,00",
        "Outras Despesas: R$ 0,00", f"Valor Total da Nota: R$ {_br(total)}",
    ]
    write_pdf(path, lines)


def nfse_pdf(path: Path) -> None:
    lines = [
        "NFS-e - Nota Fiscal de Serviço Eletrônica (EXEMPLO FICTICIO)",
        "Número: 88", "Data de Emissão: 20/06/2026",
        "Prestador: Consultoria Exemplo ME", f"CNPJ Prestador: {PREST}",
        "Tomador: Tomador Ficticio Ltda", f"CPF/CNPJ Tomador: {TOMADOR}",
        "Valor dos Serviços: R$ 8.000,00", "Deduções: R$ 0,00", "Descontos: R$ 0,00",
        "Base de Cálculo: R$ 8.000,00", "Alíquota ISS: 5,00%", "Valor ISS: R$ 400,00",
        "ISS Retido: Não", "Valor Líquido: R$ 8.000,00",
    ]
    write_pdf(path, lines)


# --------------------------------------------------------------------- main
def generate(out: Path) -> dict[str, Path]:
    xml_dir, pdf_dir = out / "xml", out / "pdf"
    xml_dir.mkdir(parents=True, exist_ok=True)
    pdf_dir.mkdir(parents=True, exist_ok=True)

    bad_cnpj = EMIT[:-1] + ("0" if EMIT[-1] != "0" else "1")
    xmls = {
        "nfe_valida.xml": nfe_xml(),
        "nfe_cnpj_emitente_invalido.xml": nfe_xml(numero=1002, emit_cnpj=bad_cnpj),
        "nfe_cpf_destinatario_valido.xml": nfe_xml(numero=1003, dest_doc=VALID_CPF),
        "nfe_cpf_destinatario_invalido.xml": nfe_xml(numero=1004, dest_doc="12345678900"),
        "nfe_total_divergente.xml": nfe_xml(numero=1005, total_override="9999.99"),
        "nfe_soma_itens_divergente.xml": nfe_xml(numero=1006, vprod_override="1.00", total_override="11.00"),
        "nfe_cfop_invalido.xml": nfe_xml(numero=1007, cfop="9999"),
        "nfe_cfop_uf_incoerente.xml": nfe_xml(numero=1008, cfop="6102", dest_uf="SP"),
        "nfe_chave_invalida.xml": nfe_xml(numero=1009, key_override="1" * 44),
        "nfe_data_futura.xml": nfe_xml(numero=1010, data="2099-01-01"),
        "nfse_valida.xml": nfse_xml(),
        "nfse_iss_divergente.xml": nfse_xml(numero=58, iss="123.45"),
        "nfse_cnpj_prestador_invalido.xml": nfse_xml(numero=59, prest="11111111111111"),
        "xml_malformado.xml": "<?xml version='1.0'?><nfeProc><NFe><infNFe>",
        "xml_nao_fiscal.xml": "<?xml version='1.0'?><pedido><id>1</id></pedido>",
    }
    created = {}
    for name, content in xmls.items():
        created[name] = xml_dir / name
        created[name].write_text(content, encoding="utf-8")

    danfe_pdf(pdf_dir / "danfe_valida.pdf")
    danfe_pdf(pdf_dir / "danfe_total_divergente.pdf", total_override="1.00", numero=2003)
    nfse_pdf(pdf_dir / "nfse_valida.pdf")
    (pdf_dir / "pdf_corrompido.pdf").write_bytes(b"%PDF-1.4\nisto nao e um pdf de verdade")
    for p in pdf_dir.glob("*.pdf"):
        created[p.name] = p
    return created


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "samples"
    files = generate(target)
    print(f"{len(files)} arquivos de exemplo gerados em {target}")
