import streamlit as st

from main_functions import footnote, load_base_css, process_uploaded_file
from utils.data_loader import ONLINE_MAX_FILE_MB, ONLINE_MAX_FILES, ONLINE_MAX_TOTAL_ROWS

st.set_page_config(page_title="Upload de Arquivos", page_icon="📁", layout="wide")
load_base_css()

if "uploaded_files_data" not in st.session_state:
    st.session_state.uploaded_files_data = {}

st.title("Upload de Arquivos CSV")
st.info(
    f"**Limites do site online:** até **{ONLINE_MAX_FILES} arquivos** simultâneos de até "
    f"**{ONLINE_MAX_FILE_MB} MB** cada (máx. de **{ONLINE_MAX_TOTAL_ROWS:,} registros** "
    f"combinados, gerando um HTML leve de ~1–4 MB). "
    f"As colunas de harmônicos são ignoradas automaticamente na leitura. "
    f"Se tiver uma pasta com muitos arquivos de ~300 MB, use a aba **Executável Offline (.exe)**."
)

uploaded_files = st.file_uploader(
    "Carregue seus arquivos CSV do MAR722",
    type=["csv"],
    accept_multiple_files=True,
)

if uploaded_files:
    for uploaded_file in uploaded_files:
        file_mb = len(uploaded_file.getvalue()) / (1024 * 1024)
        if file_mb > ONLINE_MAX_FILE_MB:
            st.warning(
                f"⚠️ '{uploaded_file.name}' possui {file_mb:.1f} MB (acima de "
                f"{ONLINE_MAX_FILE_MB} MB). Se falhar na nuvem por memória, "
                f"use o Executável Offline (.exe)."
            )
        if uploaded_file.name not in st.session_state.uploaded_files_data:
            with st.spinner(f"Processando {uploaded_file.name}..."):
                st.session_state.uploaded_files_data[uploaded_file.name] = process_uploaded_file(
                    uploaded_file
                )

if st.session_state.uploaded_files_data:
    valid_files = [f for f in st.session_state.uploaded_files_data.values() if f["valid"]]
    total_size = sum(int(f.get("size", 0)) for f in valid_files)

    if len(valid_files) > ONLINE_MAX_FILES or total_size > ONLINE_MAX_TOTAL_ROWS:
        st.warning(
            f"⚠️ Você carregou **{len(valid_files)} arquivos** ({total_size:,} registros), "
            f"acima do recomendado online ({ONLINE_MAX_FILES} arquivos / "
            f"{ONLINE_MAX_TOTAL_ROWS:,} registros). O HTML pode ficar pesado no navegador; "
            f"recomendamos o **Executável Offline (.exe)**."
        )

    if valid_files:
        all_starts = [f["start_date"] for f in valid_files if f.get("start_date")]
        all_ends = [f["end_date"] for f in valid_files if f.get("end_date")]

        st.sidebar.subheader("Resumo dos Dados")
        if all_starts and all_ends:
            st.sidebar.write("Data Inicial:", min(all_starts).strftime("%d/%m/%Y %H:%M:%S"))
            st.sidebar.write("Data Final:", max(all_ends).strftime("%d/%m/%Y %H:%M:%S"))
        st.sidebar.write("Total de Registros:", f"{total_size:,}")
        st.sidebar.write("Arquivos Válidos:", len(valid_files))
    else:
        st.sidebar.info("Nenhum arquivo válido carregado ainda.")

    st.markdown("---")
    st.subheader("Status dos Arquivos")

    for filename, file_info in list(st.session_state.uploaded_files_data.items()):
        fs_hz = float(file_info.get("fs_hz", 0.0) or 0.0)
        dt_s = float(file_info.get("dt_median_s", 0.0) or 0.0)
        size = int(file_info.get("size", 0))
        badge = f" · {fs_hz:.3g} Hz ({dt_s:.3g}s) · {size:,} reg." if file_info["valid"] else ""

        with st.expander(
            f"{'✅' if file_info['valid'] else '❌'} {filename}{badge}",
            expanded=not file_info["valid"],
        ):
            if file_info["valid"]:
                start_str = (
                    file_info["start_date"].strftime("%d/%m/%Y %H:%M:%S")
                    if file_info.get("start_date")
                    else "—"
                )
                end_str = (
                    file_info["end_date"].strftime("%d/%m/%Y %H:%M:%S")
                    if file_info.get("end_date")
                    else "—"
                )
                kwh = file_info.get("energy_kwh_delta")
                kwh_str = f"{kwh:,.2f} kWh" if kwh is not None else "—"
                st.success(
                    f"Arquivo válido! Período: **{start_str}** até **{end_str}** | "
                    f"Freq. amostragem: **{fs_hz:.4f} Hz** (Δt = {dt_s:.2f} s) | "
                    f"Energia medida (Δ): **{kwh_str}**"
                )
            else:
                for error in file_info["errors"]:
                    st.error(f"❌ {error}")
            for warning in file_info["warnings"]:
                st.warning(f"⚠️ {warning}")

            if st.button(f"Remover {filename}", key=f"remove_{filename}"):
                del st.session_state.uploaded_files_data[filename]
                st.rerun()

    if st.button("Limpar Todos os Arquivos", type="secondary"):
        st.session_state.uploaded_files_data = {}
        st.rerun()
else:
    st.info("Por favor, carregue um ou mais arquivos CSV para começar a análise.")

footnote("cartoon_me.png", "José ALVES", "2026", "2.1.0", "https://jeduapf.github.io/")
