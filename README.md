# ⚡ Analisador de Dados Elétricos (MAR722)

Aplicativo web interativo desenvolvido com **Streamlit** e **Plotly** para carregar, combinar e analisar arquivos CSV de analisadores de energia **MAR722 da Megabras**.

---

## 📝 Funcionalidades

- **Leitura otimizada de CSVs:** ignora colunas de harmônicos/interharmônicos na leitura (`usecols`) para carregar rapidamente arquivos grandes.
- **Concatenação multi-frequência sem perda de dados:** calcula a frequência de amostragem ($f_s$) e intervalo ($\Delta t$) de cada arquivo individualmente e concatena todos os registros em ordem cronológica sem reamostragem destrutiva.
- **Gráficos `plotly_white` responsivos:** layout adaptado para desktop e celular, com separadores tracejados entre arquivos e exibição da frequência de amostragem.
- **Bandas de erro `MIN–MAX` ao redor de `AVG`:** faixa sombreada na mesma cor e vinculada à legenda da curva média (`legendgroup`).
- **Tensão com faixas de conformidade:** banda nominal de $\pm 5\%$ e limites críticos configuráveis, além de canal de neutro.
- **Corrente, Potência (`P`, `S`, `Q`) e Energia medida (`kWh`, `kVAh`)**.
- **Fator de Potência medido (`TPF` / `DPF`)**, **Balanço de Fases**, **Desequilíbrio medido (`VNEG`, `VZERO`, `INEG`, `IZERO`)**, **Frequência** e **THD**.

---

## 📂 Estrutura do Projeto

```text
AnalisadorApp/
├─ .streamlit/
│  └─ config.toml              # Tema claro padrão
├─ assets/
│  └─ base.css                 # Estilos responsivos (desktop e celular)
├─ utils/
│  ├─ data_loader.py           # Ingestão filtrada, validação e concatenação multi-frequência
│  └─ plots.py                 # Gráficos Plotly (plotly_white) e bandas MIN-MAX
├─ tests/
│  └─ test_app.py              # Testes automatizados
├─ Home.py                     # Página inicial
├─ main_functions.py           # Helpers de interface e cache Streamlit
├─ pages/
│  ├─ 1_Upload de Arquivos.py  # Upload e metadados por arquivo
│  └─ 2_Resultados.py          # Visualizações e exportação
├─ requirements.txt
└─ README.md
```

---

## 🚀 Como Executar

```bash
pip install -r requirements.txt
streamlit run Home.py
```

## 👤 Desenvolvedor

**José ALVES** - [Site pessoal](https://jeduapf.github.io)
