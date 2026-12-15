import streamlit as st

from main_functions import footnote, load_base_css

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

Use o menu à esquerda para acessar:
1. **Upload de Arquivos**
2. **Resultados**
"""
)

st.markdown("---")
st.subheader("Exemplo do modelo MAR722")
st.image("modelo.jpeg", caption="Analisador MAR722 - Megabras", use_container_width=True)

footnote("cartoon_me.png", "José ALVES", "2026", "2.0.0", "https://jeduapf.github.io/")
