# Validador e Extrator de NF-e / NFS-e

Ferramenta de linha de comando em Python que **lê XMLs e PDFs de notas fiscais**, **valida** CNPJ/CPF, CFOP, chave de acesso e totais, e **gera um relatório em Excel**.

> ⚠️ Todas as notas em `samples/` são **fictícias** (empresas e documentos inexistentes, com dígitos verificadores válidos apenas para fins de teste).

## O que ele faz

| Área | Detalhes |
|---|---|
| **Formatos** | NF-e (XML layout 4.00 e PDF/DANFE), NFS-e (XML padrão ABRASF e PDF) |
| **CNPJ / CPF** | Dígitos verificadores, sequências repetidas, **CNPJ alfanumérico** (vigente desde 07/2026) |
| **CFOP** | Estrutura (4 dígitos, iniciando em 1/2/3/5/6/7), tabela de referência, coerência entrada/saída e dentro/fora do estado (UF emitente × destinatário) |
| **Chave de acesso** | 44 posições, dígito verificador (módulo 11) e consistência com CNPJ, número e mês/ano da nota |
| **Totais** | Soma dos itens × vProd, qtd × unitário, `vNF = vProd − desc + frete + seguro + outras + ST + IPI`; NFS-e: base do ISS, ISS = base × alíquota, valor líquido (com ISS retido) — tolerância de R$ 0,01 |
| **Datas** | Campo obrigatório e data de emissão futura |
| **Relatório** | `.xlsx` com abas **Resumo**, **Notas**, **Itens** e **Problemas** (cores por status, filtros, formato monetário) |
| **Robustez** | Um arquivo ruim nunca derruba o lote; XML lido com `defusedxml` (proteção contra XXE / billion laughs) |

## Instalação

```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
```

## Uso

```bash
# Gera as notas fictícias de exemplo (já vêm commitadas em samples/)
python scripts/generate_samples.py

# Valida arquivos ou pastas (recursivo) e gera o Excel
nfe-validator validate samples -o relatorio_notas.xlsx

# Mais detalhes no console + log completo em arquivo
nfe-validator validate samples -vv --log-file logs/run.log

# Extrai os dados para JSON
nfe-validator extract samples/xml/nfe_valida.xml -o dados.json

# Também funciona como módulo
python -m nfe_validator validate samples
```

Opções principais: `-o/--output`, `-v/-vv` (INFO/DEBUG), `-q` (só erros), `--log-file`, `--strict` (avisos também falham).

**Códigos de saída:** `0` tudo válido · `1` há notas inválidas ou falhas de leitura · `2` uso incorreto / nada encontrado.

## Interface web (opcional)

```bash
pip install -e ".[web]"
streamlit run app.py
```

Arraste XMLs/PDFs (ou clique em *Carregar exemplos fictícios*), veja o resumo e os problemas na tela e baixe o relatório Excel.

## Estrutura

```
validador-extrator-nfe-nfse/
├── src/nfe_validator/
│   ├── cli.py              # argparse: subcomandos validate / extract
│   ├── processor.py        # orquestra o lote e isola falhas por arquivo
│   ├── parsers/            # xml_parser.py (NF-e, NFS-e) · pdf_parser.py (pypdf)
│   ├── rules.py            # regras de negócio → lista de Issue (ERRO/AVISO)
│   ├── validators.py       # CNPJ, CPF, CFOP, chave de acesso (funções puras)
│   ├── report.py           # relatório Excel (openpyxl)
│   ├── models.py           # Invoice, Item, Issue, FileResult
│   ├── exceptions.py       # FileReadError, ParseError, UnsupportedDocumentError
│   └── logging_config.py   # console + arquivo
├── app.py                  # interface web (Streamlit)
├── tests/                  # pytest (73 testes, ~93% de cobertura)
├── scripts/generate_samples.py   # gera XML/PDF fictícios (válidos e com defeitos)
└── samples/                # notas de exemplo
```

## Testes

```bash
pytest                                   # roda tudo
pytest --cov=nfe_validator --cov-report=term-missing
```

Os testes geram as notas fictícias em diretório temporário, cobrindo caminho feliz e cada regra de falha (CNPJ inválido, total divergente, CFOP incoerente, XML malformado, PDF corrompido, entidades XML maliciosas, etc.).

## Decisões de projeto e limitações

- **PDF não tem layout padronizado.** O parser lê PDFs de texto com linhas `Rótulo: valor` (formato dos exemplos). DANFEs reais variam por emissor, e PDFs escaneados precisariam de OCR — nesses casos a ferramenta reporta erro explícito em vez de adivinhar. O XML é sempre a fonte preferencial.
- **NFS-e não tem schema único no país**; o parser cobre o padrão ABRASF. Outros municípios exigiriam novos parsers (a arquitetura permite: um parser por layout devolvendo `Invoice`).
- **Tabela de CFOP** é um subconjunto dos códigos mais comuns; códigos válidos fora dela geram *aviso*, não erro.
- Não consulta a SEFAZ: valida consistência interna do documento, não sua autorização.

## Licença

MIT
