import streamlit as st

from main_functions import (
    footnote,
    load_base_css,
    load_combined_data,
    render_file_pills,
    render_kpi_cards,
)
from utils.data_loader import extract_file_segments
from utils.plots import (
    MOBILE_PLOTLY_CONFIG,
    plot_current_phases,
    plot_energy_measured,
    plot_files_timeline,
    plot_frequency,
    plot_neutral_channels,
    plot_phase_balance_bar,
    plot_phase_share_timeseries,
    plot_power_by_phase,
    plot_power_factor,
    plot_power_totals,
    plot_thd,
    plot_unbalance_metrics,
    plot_voltage_phases,
)
from utils.report_html import build_full_html_report

st.set_page_config(page_title="Resultados", page_icon="📊", layout="wide")
load_base_css()

if "uploaded_files_data" not in st.session_state:
    st.session_state.uploaded_files_data = {}

st.title("Resultados da Análise")

combined_df, files_summary_df = load_combined_data(st.session_state.uploaded_files_data)

if combined_df.empty:
    st.info("Por favor, carregue arquivos válidos na página 'Upload de Arquivos'.")
    footnote("cartoon_me.png", "José ALVES", "2026", "2.0.0", "https://jeduapf.github.io/")
    st.stop()

segments = extract_file_segments(combined_df)
render_file_pills(files_summary_df)

suggested_v = (
    int(files_summary_df["v_nom_suggested"].mode().iloc[0])
    if "v_nom_suggested" in files_summary_df.columns and not files_summary_df.empty
    else 220
)
preset_options = [127, 220, 380, 440]
default_idx = preset_options.index(suggested_v) if suggested_v in preset_options else 1

with st.expander("⚙️ Configurações dos Gráficos & Arquivos", expanded=False):
    c1, c2, c3 = st.columns(3)
    with c1:
        v_preset = st.selectbox(
            "Tensão Nominal (V)",
            options=[*preset_options, "Personalizada"],
            index=default_idx,
        )
        if v_preset == "Personalizada":
            v_nom = float(st.number_input("Valor Nominal (V)", min_value=10.0, value=220.0))
        elif isinstance(v_preset, (int, float)):
            v_nom = float(v_preset)
        else:
            v_nom = 220.0

        target_pf = float(
            st.number_input(
                "Fator de Potência de Referência",
                min_value=0.50,
                max_value=1.00,
                value=0.92,
                step=0.01,
            )
        )
    with c2:
        show_band = st.toggle("Exibir banda de erro MIN–MAX", value=True)
        show_warning_band = st.toggle("Exibir limites críticos de tensão (-9% / +7%)", value=True)
        compress_gaps = st.toggle("Comprimir lacunas sem dados (> 15 min)", value=True)
    with c3:
        optimize_mobile = st.toggle(
            "Otimizar pontos p/ celular (preserva MIN/MAX)",
            value=True,
        )
        ma_choice = st.selectbox(
            "Média Móvel (Tensão)",
            options=[("Desativada", 0), ("1 min", 60), ("5 min", 300), ("15 min", 900)],
            format_func=lambda opt: opt[0],
        )
        ma_window_s = int(ma_choice[1])

    max_pts = 1500 if optimize_mobile else None

    st.plotly_chart(
        plot_files_timeline(files_summary_df),
        use_container_width=True,
        config=MOBILE_PLOTLY_CONFIG,
    )

max_pts = 1500 if optimize_mobile else None

tabs = st.tabs(
    [
        "⚡ Tensão",
        "🔌 Corrente",
        "🔋 Potência & Energia",
        "📐 Fator de Potência",
        "⚖️ Balanço de Fases",
        "🌊 Qualidade & Freq.",
        "📋 Resumo & Exportar",
    ]
)

# ------------------------------------------------------------------
# TAB 1: TENSÃO
# ------------------------------------------------------------------
with tabs[0]:
    v_avg_cols = [
        c
        for c in ("VRMS(V) L1 AVG", "VRMS(V) L2 AVG", "VRMS(V) L3 AVG")
        if c in combined_df.columns
    ]
    if v_avg_cols:
        v_vals = combined_df[v_avg_cols]
        v_min = float(v_vals.min().min())
        v_mean = float(v_vals.mean().mean())
        v_max = float(v_vals.max().max())
        out_mask = (v_vals < v_nom * 0.95) | (v_vals > v_nom * 1.05)
        pct_out = 100.0 * float(out_mask.any(axis=1).mean())
        render_kpi_cards(
            [
                {"label": "Tensão Mínima", "value": f"{v_min:.1f} V", "sub": "Fases L1–L3 AVG"},
                {
                    "label": "Tensão Média",
                    "value": f"{v_mean:.1f} V",
                    "sub": f"Nominal {v_nom:.0f} V",
                },
                {"label": "Tensão Máxima", "value": f"{v_max:.1f} V", "sub": "Fases L1–L3 AVG"},
                {
                    "label": "Fora da Banda ±5%",
                    "value": f"{pct_out:.1f}%",
                    "sub": f"{v_nom * 0.95:.0f}–{v_nom * 1.05:.0f} V",
                },
            ]
        )

        selected_phases = st.multiselect(
            "Fases exibidas",
            options=["L1", "L2", "L3"],
            default=["L1", "L2", "L3"],
            key="v_phases",
        )
        if selected_phases:
            fig_v = plot_voltage_phases(
                combined_df,
                files_summary_df,
                segments,
                v_nom=v_nom,
                phases=tuple(selected_phases),
                show_band=show_band,
                show_warning_band=show_warning_band,
                ma_window_s=ma_window_s,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_pts,
            )
            st.plotly_chart(fig_v, use_container_width=True, config=MOBILE_PLOTLY_CONFIG)

    if "VRMS(V) N AVG" in combined_df.columns:
        fig_vn = plot_neutral_channels(
            combined_df,
            files_summary_df,
            segments,
            channel="V",
            show_band=show_band,
            compress_gaps=compress_gaps,
            max_points_per_segment=max_pts,
        )
        st.plotly_chart(fig_vn, use_container_width=True, config=MOBILE_PLOTLY_CONFIG)

# ------------------------------------------------------------------
# TAB 2: CORRENTE
# ------------------------------------------------------------------
with tabs[1]:
    i_avg_cols = [
        c
        for c in ("IRMS(A) L1 AVG", "IRMS(A) L2 AVG", "IRMS(A) L3 AVG")
        if c in combined_df.columns
    ]
    if i_avg_cols:
        i_max_cols = [
            c
            for c in ("IRMS(A) L1 MAX", "IRMS(A) L2 MAX", "IRMS(A) L3 MAX")
            if c in combined_df.columns
        ]
        i_mean = float(combined_df[i_avg_cols].mean().mean())
        i_peak = (
            float(combined_df[i_max_cols].max().max())
            if i_max_cols
            else float(combined_df[i_avg_cols].max().max())
        )
        i_n_max = (
            float(combined_df["IRMS(A) N MAX"].max())
            if "IRMS(A) N MAX" in combined_df.columns
            else 0.0
        )
        render_kpi_cards(
            [
                {"label": "Corrente Média (Fases)", "value": f"{i_mean:.1f} A"},
                {"label": "Pico Máximo (IRMS MAX)", "value": f"{i_peak:.1f} A"},
                {"label": "Pico no Neutro (N MAX)", "value": f"{i_n_max:.1f} A"},
            ]
        )
        fig_i = plot_current_phases(
            combined_df,
            files_summary_df,
            segments,
            show_band=show_band,
            compress_gaps=compress_gaps,
            max_points_per_segment=max_pts,
        )
        st.plotly_chart(fig_i, use_container_width=True, config=MOBILE_PLOTLY_CONFIG)

    if "IRMS(A) N AVG" in combined_df.columns:
        fig_in = plot_neutral_channels(
            combined_df,
            files_summary_df,
            segments,
            channel="I",
            show_band=show_band,
            compress_gaps=compress_gaps,
            max_points_per_segment=max_pts,
        )
        st.plotly_chart(fig_in, use_container_width=True, config=MOBILE_PLOTLY_CONFIG)

# ------------------------------------------------------------------
# TAB 3: POTÊNCIA & ENERGIA
# ------------------------------------------------------------------
with tabs[2]:
    p_cards: list[dict[str, str]] = []
    if "P(kW) ALL AVG" in combined_df.columns:
        p_cards.append(
            {
                "label": "Potência Ativa Média",
                "value": f"{float(combined_df['P(kW) ALL AVG'].mean()):.2f} kW",
                "sub": f"Pico: {float(combined_df['P(kW) ALL MAX'].max()):.2f} kW"
                if "P(kW) ALL MAX" in combined_df.columns
                else "",
            }
        )
    if "S(kVA) ALL AVG" in combined_df.columns:
        p_cards.append(
            {
                "label": "Potência Aparente Média",
                "value": f"{float(combined_df['S(kVA) ALL AVG'].mean()):.2f} kVA",
                "sub": f"Pico: {float(combined_df['S(kVA) ALL MAX'].max()):.2f} kVA"
                if "S(kVA) ALL MAX" in combined_df.columns
                else "",
            }
        )
    if "Q(kvar) ALL AVG" in combined_df.columns:
        p_cards.append(
            {
                "label": "Potência Reativa Média",
                "value": f"{float(combined_df['Q(kvar) ALL AVG'].mean()):.2f} kvar",
            }
        )
    if (
        "energy_kwh_delta" in files_summary_df.columns
        and files_summary_df["energy_kwh_delta"].notna().any()
    ):
        total_kwh = float(files_summary_df["energy_kwh_delta"].dropna().sum())
        p_cards.append(
            {
                "label": "Energia Ativa Medida (Δ)",
                "value": f"{total_kwh:,.2f} kWh",
                "sub": "Soma direta dos arquivos",
            }
        )
    render_kpi_cards(p_cards)

    if any(
        c in combined_df.columns for c in ("P(kW) ALL AVG", "S(kVA) ALL AVG", "Q(kvar) ALL AVG")
    ):
        fig_pt = plot_power_totals(
            combined_df,
            files_summary_df,
            segments,
            show_band=show_band,
            compress_gaps=compress_gaps,
            max_points_per_segment=max_pts,
        )
        st.plotly_chart(fig_pt, use_container_width=True, config=MOBILE_PLOTLY_CONFIG)

    power_metric = st.selectbox(
        "Grandeza por fase",
        options=["P(kW)", "S(kVA)", "Q(kvar)"],
        index=0,
        key="power_phase_metric",
    )
    fig_pp = plot_power_by_phase(
        combined_df,
        files_summary_df,
        segments,
        metric=power_metric,
        show_band=show_band,
        compress_gaps=compress_gaps,
        max_points_per_segment=max_pts,
    )
    st.plotly_chart(fig_pp, use_container_width=True, config=MOBILE_PLOTLY_CONFIG)

    if any(c in combined_df.columns for c in ("Energy(kWh) ALL", "Energy(kVAh) ALL")):
        fig_en = plot_energy_measured(
            combined_df,
            files_summary_df,
            segments,
            compress_gaps=compress_gaps,
            max_points_per_segment=max_pts,
        )
        st.plotly_chart(fig_en, use_container_width=True, config=MOBILE_PLOTLY_CONFIG)

# ------------------------------------------------------------------
# TAB 4: FATOR DE POTÊNCIA (MEDIDO)
# ------------------------------------------------------------------
with tabs[3]:
    if "TPF ALL AVG" in combined_df.columns:
        tpf = combined_df["TPF ALL AVG"].dropna()
        pct_low = 100.0 * float((tpf.abs() < target_pf).mean()) if not tpf.empty else 0.0
        render_kpi_cards(
            [
                {"label": "TPF Médio Medido", "value": f"{float(tpf.mean()):.3f}"},
                {"label": "TPF Mínimo", "value": f"{float(tpf.min()):.3f}"},
                {"label": "TPF Máximo", "value": f"{float(tpf.max()):.3f}"},
                {
                    "label": f"|TPF| < {target_pf:.2f}",
                    "value": f"{pct_low:.1f}%",
                    "sub": "do tempo medido",
                },
            ]
        )

    pf_view = st.radio(
        "Visualização de Fator de Potência",
        options=[
            ("Total Medido (TPF ALL)", "ALL"),
            ("Por Fase — Real (TPF L1–L3)", "TPF_PHASES"),
            ("Por Fase — Deslocamento (DPF L1–L3)", "DPF_PHASES"),
        ],
        format_func=lambda x: x[0],
        horizontal=True,
    )
    fig_pf = plot_power_factor(
        combined_df,
        files_summary_df,
        segments,
        mode=pf_view[1],
        target_pf=target_pf,
        show_band=show_band,
        compress_gaps=compress_gaps,
        max_points_per_segment=max_pts,
    )
    st.plotly_chart(fig_pf, use_container_width=True, config=MOBILE_PLOTLY_CONFIG)

# ------------------------------------------------------------------
# TAB 5: BALANÇO DE FASES & DESEQUILÍBRIO MEDIDO
# ------------------------------------------------------------------
with tabs[4]:
    unbal_cards: list[dict[str, str]] = []
    if "VNEG AVG" in combined_df.columns:
        unbal_cards.append(
            {
                "label": "VNEG Médio / Máx",
                "value": f"{float(combined_df['VNEG AVG'].mean()):.2f}%",
                "sub": f"Máx: {float(combined_df['VNEG MAX'].max()):.2f}%"
                if "VNEG MAX" in combined_df.columns
                else "",
            }
        )
    if "VZERO AVG" in combined_df.columns:
        unbal_cards.append(
            {
                "label": "VZERO Médio / Máx",
                "value": f"{float(combined_df['VZERO AVG'].mean()):.2f}%",
                "sub": f"Máx: {float(combined_df['VZERO MAX'].max()):.2f}%"
                if "VZERO MAX" in combined_df.columns
                else "",
            }
        )
    if "INEG AVG" in combined_df.columns:
        unbal_cards.append(
            {
                "label": "INEG Médio",
                "value": f"{float(combined_df['INEG AVG'].mean()):.1f}%",
            }
        )
    if "IZERO AVG" in combined_df.columns:
        unbal_cards.append(
            {
                "label": "IZERO Médio",
                "value": f"{float(combined_df['IZERO AVG'].mean()):.1f}%",
            }
        )
    render_kpi_cards(unbal_cards)

    st.plotly_chart(
        plot_phase_balance_bar(combined_df),
        use_container_width=True,
        config=MOBILE_PLOTLY_CONFIG,
    )

    share_metric = st.selectbox(
        "Participação temporal por fase",
        options=["IRMS(A)", "S(kVA)", "P(kW)"],
        index=0,
        key="share_metric",
    )
    st.plotly_chart(
        plot_phase_share_timeseries(
            combined_df,
            files_summary_df,
            segments,
            metric=share_metric,
            compress_gaps=compress_gaps,
            max_points_per_segment=max_pts,
        ),
        use_container_width=True,
        config=MOBILE_PLOTLY_CONFIG,
    )

    if any(c in combined_df.columns for c in ("VNEG AVG", "VZERO AVG")):
        st.plotly_chart(
            plot_unbalance_metrics(
                combined_df,
                files_summary_df,
                segments,
                kind="V",
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_pts,
            ),
            use_container_width=True,
            config=MOBILE_PLOTLY_CONFIG,
        )

    if any(c in combined_df.columns for c in ("INEG AVG", "IZERO AVG")):
        st.plotly_chart(
            plot_unbalance_metrics(
                combined_df,
                files_summary_df,
                segments,
                kind="I",
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_pts,
            ),
            use_container_width=True,
            config=MOBILE_PLOTLY_CONFIG,
        )

# ------------------------------------------------------------------
# TAB 6: QUALIDADE & FREQUÊNCIA
# ------------------------------------------------------------------
with tabs[5]:
    if "FREQ AVG" in combined_df.columns:
        st.plotly_chart(
            plot_frequency(
                combined_df,
                files_summary_df,
                segments,
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_pts,
            ),
            use_container_width=True,
            config=MOBILE_PLOTLY_CONFIG,
        )

    if any(c in combined_df.columns for c in ("VTHD L1 AVG", "VTHD L2 AVG", "VTHD L3 AVG")):
        st.plotly_chart(
            plot_thd(
                combined_df,
                files_summary_df,
                segments,
                kind="V",
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_pts,
            ),
            use_container_width=True,
            config=MOBILE_PLOTLY_CONFIG,
        )

    if any(c in combined_df.columns for c in ("ITHD L1 AVG", "ITHD L2 AVG", "ITHD L3 AVG")):
        st.plotly_chart(
            plot_thd(
                combined_df,
                files_summary_df,
                segments,
                kind="I",
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_pts,
            ),
            use_container_width=True,
            config=MOBILE_PLOTLY_CONFIG,
        )

# ------------------------------------------------------------------
# TAB 7: RESUMO & EXPORTAR
# ------------------------------------------------------------------
with tabs[6]:
    st.subheader("Metadados por Arquivo (Frequência de Amostragem & Energia)")
    display_meta = files_summary_df.copy()
    display_meta = display_meta.rename(
        columns={
            "file_order": "#",
            "name": "Arquivo",
            "start_date": "Início",
            "end_date": "Fim",
            "size": "Registros",
            "dt_median_s": "Δt Mediano (s)",
            "fs_hz": "Freq. Amostragem (Hz)",
            "energy_kwh_delta": "Δ Energia Ativa (kWh)",
            "energy_kvah_delta": "Δ Energia Aparente (kVAh)",
            "tpf_mean": "TPF Médio",
        }
    )
    cols_show = [
        c
        for c in (
            "#",
            "Arquivo",
            "Início",
            "Fim",
            "Registros",
            "Δt Mediano (s)",
            "Freq. Amostragem (Hz)",
            "Δ Energia Ativa (kWh)",
            "Δ Energia Aparente (kVAh)",
            "TPF Médio",
        )
        if c in display_meta.columns
    ]
    st.dataframe(display_meta[cols_show], use_container_width=True, hide_index=True)

    st.subheader("Estatísticas Resumidas")
    stat_groups = {
        "Tensão (V)": [
            c
            for c in ("VRMS(V) L1 AVG", "VRMS(V) L2 AVG", "VRMS(V) L3 AVG", "VRMS(V) N AVG")
            if c in combined_df.columns
        ],
        "Corrente (A)": [
            c
            for c in ("IRMS(A) L1 AVG", "IRMS(A) L2 AVG", "IRMS(A) L3 AVG", "IRMS(A) N AVG")
            if c in combined_df.columns
        ],
        "Potência & FP": [
            c
            for c in (
                "P(kW) ALL AVG",
                "S(kVA) ALL AVG",
                "Q(kvar) ALL AVG",
                "TPF ALL AVG",
                "FREQ AVG",
            )
            if c in combined_df.columns
        ],
        "Desequilíbrio & THD (%)": [
            c
            for c in (
                "VNEG AVG",
                "VZERO AVG",
                "INEG AVG",
                "IZERO AVG",
                "VTHD L1 AVG",
                "ITHD L1 AVG",
            )
            if c in combined_df.columns
        ],
    }
    for group_title, group_cols in stat_groups.items():
        if group_cols:
            st.markdown(f"#### {group_title}")
            st.dataframe(
                combined_df[group_cols].describe().T[["count", "mean", "std", "min", "50%", "max"]],
                use_container_width=True,
            )

    csv_export = combined_df.to_csv(index=False).encode("utf-8")
    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        st.download_button(
            "⬇️ Baixar CSV Combinado (Sem Harmônicos, Sem Perda de Dados)",
            data=csv_export,
            file_name="dados_combinados_mar722.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with col_exp2:
        report_key = (
            len(combined_df),
            len(files_summary_df),
            v_nom,
            target_pf,
            show_band,
            show_warning_band,
            compress_gaps,
            max_pts,
        )
        if st.session_state.get("full_html_report_key") != report_key:
            st.session_state.pop("full_html_report", None)

        if st.button(
            "📄 Gerar Relatório HTML Completo (Todos os Gráficos)",
            use_container_width=True,
        ):
            with st.spinner("Gerando relatório HTML único com todos os gráficos..."):
                html_str = build_full_html_report(
                    combined_df,
                    files_summary_df,
                    v_nom=v_nom,
                    target_pf=target_pf,
                    show_band=show_band,
                    show_warning_band=show_warning_band,
                    compress_gaps=compress_gaps,
                    max_points_per_segment=800 if optimize_mobile else None,
                    include_plotlyjs="cdn",
                )
                st.session_state["full_html_report"] = html_str.encode("utf-8")
                st.session_state["full_html_report_key"] = report_key

        if "full_html_report" in st.session_state:
            size_mb = len(st.session_state["full_html_report"]) / (1024 * 1024)
            st.download_button(
                f"⬇️ Baixar HTML Completo ({size_mb:.2f} MB)",
                data=st.session_state["full_html_report"],
                file_name="relatorio_mar722_completo.html",
                mime="text/html",
                use_container_width=True,
            )

footnote("cartoon_me.png", "José ALVES", "2026", "2.1.0", "https://jeduapf.github.io/")
