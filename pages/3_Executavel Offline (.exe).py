from pathlib import Path

import streamlit as st

from main_functions import footnote, load_base_css
from utils.data_loader import ONLINE_MAX_FILE_MB, ONLINE_MAX_FILES, ONLINE_MAX_TOTAL_ROWS

st.set_page_config(page_title="Executável Offline (.exe)", page_icon="💻", layout="wide")
load_base_css()

GITHUB_RELEASE_EXE_URL = (
    "https://github.com/jeduapf/AnalisadorApp/releases/latest/download/AnalisadorMAR722.exe"
)
LOCAL_EXE_CANDIDATES = (
    Path("dist/AnalisadorMAR722.exe"),
    Path("assets/AnalisadorMAR722.exe"),
)

st.title("Executável Offline para Grandes Volumes (.exe)")

st.markdown(
    f"""
### Quando usar a versão online vs. o executável `.exe`?

Cada CSV bruto do analisador MAR722 (com 1.800 colunas de harmônicos) costuma ter
em torno de **170 MB a 300 MB**. Embora o aplicativo ignore os harmônicos na leitura,
o navegador e o servidor online precisam receber o arquivo inteiro durante o upload:

- **Versão Online (Streamlit):** recomendada para até **{ONLINE_MAX_FILES} arquivos**
  de até **{ONLINE_MAX_FILE_MB} MB** cada (máx. ~**{ONLINE_MAX_TOTAL_ROWS:,} registros**
  combinados; se cada CSV tiver ~300 MB, envie 1–2 por vez). Gera um HTML único leve
  (~1–4 MB) pronto para envio por e-mail ou WhatsApp.
- **Executável Offline (`AnalisadorMAR722.exe`):** sem limite de quantidade ou tamanho!
  Basta executar, selecionar a **pasta** com todos os CSVs (mesmo dezenas de arquivos de
  300 MB com frequências diferentes) e ele gera automaticamente o arquivo único
  `relatorio_mar722_completo.html` na própria pasta.
"""
)

st.markdown("---")
st.subheader("Baixar o Executável (Windows)")

local_exe = next((p for p in LOCAL_EXE_CANDIDATES if p.exists()), None)
if local_exe is not None:
    exe_size_mb = local_exe.stat().st_size / (1024 * 1024)
    st.success(f"Executável disponível localmente: `{local_exe}` ({exe_size_mb:.1f} MB)")
    st.download_button(
        label=f"⬇️ Baixar AnalisadorMAR722.exe ({exe_size_mb:.1f} MB)",
        data=local_exe.read_bytes(),
        file_name="AnalisadorMAR722.exe",
        mime="application/octet-stream",
        type="primary",
    )
else:
    st.info(
        "No servidor online, o `.exe` é distribuído via GitHub Releases (para não "
        "ultrapassar o limite de 100 MB por arquivo do Git)."
    )
    st.link_button(
        "⬇️ Baixar AnalisadorMAR722.exe (GitHub Releases)",
        url=GITHUB_RELEASE_EXE_URL,
        type="primary",
    )

st.markdown("---")
st.subheader("Como usar o AnalisadorMAR722.exe")
st.markdown(
    """
1. Dê um **duplo clique** em `AnalisadorMAR722.exe` (ou execute no terminal:
   `AnalisadorMAR722.exe --folder "C:\\caminho\\para\\pasta"`).
2. Selecione a pasta com os arquivos `.csv` do MAR722 e informe a tensão nominal (ex.: `220`).
3. Aguarde a leitura automática (harmônicos são ignorados para máxima velocidade).
4. O arquivo **`relatorio_mar722_completo.html`** será salvo na mesma pasta e aberto no navegador.
   - Dica: para abrir o HTML mesmo sem internet, use `--offline-js` no terminal.
"""
)

with st.expander("🛠️ Código fonte / Gerar o .exe localmente"):
    runner_path = Path("desktop_runner.py")
    if runner_path.exists():
        st.download_button(
            "⬇️ Baixar desktop_runner.py",
            data=runner_path.read_bytes(),
            file_name="desktop_runner.py",
            mime="text/x-python",
        )
    st.code("pip install pyinstaller\npython build_exe.py", language="bash")

footnote("cartoon_me.png", "José ALVES", "2026", "2.1.0", "https://jeduapf.github.io/")
