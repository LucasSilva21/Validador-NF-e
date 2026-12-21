import json
import logging

import openpyxl
import pytest

from nfe_validator.cli import main
from nfe_validator.processor import collect_files, process_all, process_file
from nfe_validator.report import write_report


def test_collect_files_recursivo_ignora_outros(samples, tmp_path):
    (samples["nfe_valida.xml"].parent / "leia.txt").write_text("x")
    files = collect_files([samples["nfe_valida.xml"].parent.parent])
    assert files and all(f.suffix in (".xml", ".pdf") for f in files)


def test_falha_em_um_arquivo_nao_derruba_o_lote(samples, tmp_path):
    results = process_all([samples["nfe_valida.xml"], samples["xml_malformado.xml"], tmp_path / "fantasma.xml"])
    assert [r.status for r in results] == ["VÁLIDA", "FALHA NA LEITURA", "FALHA NA LEITURA"]
    assert "não encontrado" in results[2].error.lower()


def test_extensao_nao_suportada(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x")
    assert process_file(f).error.startswith("Extensão não suportada")


def test_relatorio_excel(samples, tmp_path):
    results = process_all([samples["nfe_valida.xml"], samples["nfe_total_divergente.xml"],
                           samples["xml_malformado.xml"], samples["danfe_valida.pdf"]])
    out = write_report(results, tmp_path / "sub" / "r.xlsx")
    wb = openpyxl.load_workbook(out)
    assert wb.sheetnames == ["Resumo", "Notas", "Itens", "Problemas"]
    assert wb["Notas"].max_row == 5
    status = [row[14].value for row in wb["Notas"].iter_rows(min_row=2)]
    assert status == ["VÁLIDA", "INVÁLIDA", "FALHA NA LEITURA", "VÁLIDA"]
    problem_codes = {row[2].value for row in wb["Problemas"].iter_rows(min_row=2)}
    assert {"TOTAL_NOTA_DIVERGENTE", "FALHA_LEITURA"} <= problem_codes
    assert wb["Itens"].max_row == 1 + 2 + 2 + 2  # cabeçalho + 2 itens em cada uma das 3 notas legíveis


def test_cli_validate_exit_codes(samples, tmp_path, capsys):
    ok = main(["validate", str(samples["nfe_valida.xml"]), "-o", str(tmp_path / "ok.xlsx")])
    bad = main(["validate", str(samples["nfe_total_divergente.xml"]), "-o", str(tmp_path / "bad.xlsx")])
    assert (ok, bad) == (0, 1)
    assert (tmp_path / "ok.xlsx").exists()
    assert "Relatório" in capsys.readouterr().out


def test_cli_pasta_vazia_retorna_2(tmp_path):
    empty = tmp_path / "vazia"
    empty.mkdir()
    assert main(["validate", str(empty), "-o", str(tmp_path / "x.xlsx")]) == 2


def test_cli_extract_json(samples, tmp_path):
    out = tmp_path / "dados.json"
    assert main(["extract", str(samples["nfse_valida.xml"]), "-o", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data[0]["nota"]["tipo"] == "NFS-e"
    assert data[0]["nota"]["valor_total"] == "5000.00"


def test_cli_sem_argumentos_sai_com_erro_de_uso():
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2


def test_cli_log_file(samples, tmp_path):
    log_file = tmp_path / "logs" / "run.log"
    main(["validate", str(samples["xml_malformado.xml"]), "-o", str(tmp_path / "r.xlsx"), "--log-file", str(log_file), "-q"])
    logging.shutdown()
    assert "XML malformado" in log_file.read_text(encoding="utf-8")
