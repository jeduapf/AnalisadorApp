import streamlit as st

from main_functions import footnote, load_base_css
from utils.data_loader import ONLINE_MAX_FILE_MB, ONLINE_MAX_FILES, ONLINE_MAX_TOTAL_ROWS

st.set_page_config(
    page_title="Bem-vindo",
    page_icon="⚡",
    layout="wide",
)
load_base_css()

st.title("Analisador de Dados Elétricos — MAR722")
st.write(
    """
Este aplicativo permite:
- Carregar múltiplos arquivos CSV de analisadores **MAR722 da Megabras**
  (mesmo com **frequências de amostragem diferentes**, sem perda de dados)
- Ignorar automaticamente colunas de harmônicos na leitura para carregamento rápido
- Visualizar gráficos em fundo branco (`plotly_white`), responsivos para desktop e celular:
  - **Tensão RMS** com faixas de conformidade (±5%) e bandas **MIN–MAX** na média
  - **Corrente RMS** por fase e neutro
  - **Potência (P, S, Q)** e **Energia medida (kWh / kVAh)**
  - **Fator de Potência medido (TPF / DPF)**
  - **Balanço de fases** e **desequilíbrio medido (VNEG, VZERO, INEG, IZERO)**
  - **Frequência da rede e THD**
- Baixar um **Relatório HTML Único** leve com todos os gráficos e tabelas

Use o menu à esquerda para acessar:
1. **Upload de Arquivos**
2. **Resultados**
3. **Executável Offline (.exe)** — para pastas inteiras sem limite de arquivos
"""
)

st.info(
    f"**Limites recomendados do aplicativo online:** até **{ONLINE_MAX_FILES} arquivos** "
    f"de até **{ONLINE_MAX_FILE_MB} MB** cada (máx. ~**{ONLINE_MAX_TOTAL_ROWS:,} registros** "
    f"combinados; envie 1–2 arquivos por vez se cada CSV tiver ~300 MB). "
    f"Para volumes maiores, baixe o **Executável Offline (.exe)** no menu lateral."
)

st.markdown("---")
st.subheader("Exemplo do modelo MAR722")
st.image("modelo.jpeg", caption="Analisador MAR722 - Megabras", use_container_width=True)

footnote("cartoon_me.png", "José ALVES", "2026", "2.1.0", "https://jeduapf.github.io/")
