"""Interface web (Streamlit): arraste XMLs/PDFs, veja a validação e baixe o Excel.

Execute com:  streamlit run app.py
"""

import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from nfe_validator.processor import process_file
from nfe_validator.report import write_report

st.set_page_config(page_title="Validador de NF-e / NFS-e", page_icon="🧾", layout="wide")
st.title("🧾 Validador e Extrator de NF-e / NFS-e")
st.caption("Envie XMLs ou PDFs de notas fiscais. Use apenas notas fictícias ou de teste.")

files = st.file_uploader("Notas fiscais", type=["xml", "pdf"], accept_multiple_files=True)

if st.button("Carregar exemplos fictícios"):
    st.session_state["use_samples"] = True

paths: list[Path] = []
tmp = Path(tempfile.mkdtemp(prefix="nfe_"))
if files:
    for f in files:
        target = tmp / Path(f.name).name  # evita path traversal no nome enviado
        target.write_bytes(f.getbuffer())
        paths.append(target)
elif st.session_state.get("use_samples"):
    paths = sorted((Path(__file__).parent / "samples").rglob("*.[xp][md][lf]"))

if paths:
    results = [process_file(p) for p in paths]
    counts = pd.Series([r.status for r in results]).value_counts()
    cols = st.columns(4)
    for col, status in zip(cols, ["VÁLIDA", "COM AVISOS", "INVÁLIDA", "FALHA NA LEITURA"]):
        col.metric(status.title(), int(counts.get(status, 0)))

    st.subheader("Notas")
    st.dataframe(
        pd.DataFrame(
            {
                "Arquivo": r.source.name,
                "Tipo": r.invoice.tipo if r.invoice else "",
                "Número": r.invoice.numero if r.invoice else "",
                "Emitente": r.invoice.emitente_nome if r.invoice else "",
                "Valor total": float(r.invoice.valor_total) if r.invoice and r.invoice.valor_total is not None else None,
                "Status": r.status,
            }
            for r in results
        ),
        width="stretch", hide_index=True,
    )

    st.subheader("Problemas encontrados")
    problems = [
        {"Arquivo": r.source.name, "Severidade": i.severity.value, "Código": i.code, "Descrição": i.message}
        for r in results for i in r.issues
    ] + [
        {"Arquivo": r.source.name, "Severidade": "ERRO", "Código": "FALHA_LEITURA", "Descrição": r.error}
        for r in results if r.error
    ]
    st.dataframe(pd.DataFrame(problems), width="stretch", hide_index=True) if problems else st.success("Nenhum problema!")

    report = write_report(results, tmp / "relatorio_notas.xlsx")
    st.download_button("⬇️ Baixar relatório Excel", report.read_bytes(), "relatorio_notas.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
