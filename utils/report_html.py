"""Unified single-file HTML report builder for Streamlit and offline executable."""

from __future__ import annotations

from datetime import datetime
from html import escape
from typing import Any

import pandas as pd
import plotly.graph_objects as go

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

REPORT_CSS = """
body {
    margin: 0;
    padding: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #f8fafc;
    color: #0f172a;
}
.container {
    max-width: 1320px;
    margin: 0 auto;
    padding: 1.25rem 1rem 3rem 1rem;
}
.header {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 1.25rem;
    margin-bottom: 1rem;
}
.header h1 {
    margin: 0 0 0.35rem 0;
    font-size: 1.55rem;
}
.header p {
    margin: 0;
    color: #475569;
    font-size: 0.92rem;
}
.toc {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-top: 0.85rem;
}
.toc a {
    text-decoration: none;
    background: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
    border-radius: 999px;
    padding: 0.3rem 0.75rem;
    font-size: 0.82rem;
    font-weight: 600;
}
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 0.75rem;
    margin: 1rem 0;
}
.kpi-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 0.85rem 1rem;
}
.kpi-label {
    font-size: 0.76rem;
    color: #64748b;
    font-weight: 700;
    text-transform: uppercase;
}
.kpi-value {
    font-size: 1.3rem;
    font-weight: 700;
    margin-top: 0.2rem;
}
.kpi-sub {
    font-size: 0.76rem;
    color: #475569;
    margin-top: 0.2rem;
}
.section {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 1rem;
    margin-top: 1rem;
}
.section h2 {
    margin: 0 0 0.75rem 0;
    font-size: 1.2rem;
    border-bottom: 1px solid #e2e8f0;
    padding-bottom: 0.45rem;
}
.chart-box {
    width: 100%;
    overflow-x: auto;
    margin-bottom: 1rem;
}
.table-wrap {
    width: 100%;
    overflow-x: auto;
    margin-top: 0.5rem;
}
table.report-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.84rem;
}
table.report-table th, table.report-table td {
    border: 1px solid #e2e8f0;
    padding: 0.45rem 0.6rem;
    text-align: left;
    white-space: nowrap;
}
table.report-table th {
    background: #f1f5f9;
    font-weight: 600;
}
@media (max-width: 768px) {
    .container {
        padding: 0.65rem 0.5rem 2rem 0.5rem;
    }
    .header h1 {
        font-size: 1.25rem;
    }
    .kpi-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 0.5rem;
    }
    .section {
        padding: 0.65rem;
    }
}
"""


def _build_kpis(
    combined_df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    v_nom: float,
    target_pf: float,
) -> list[dict[str, str]]:
    cards: list[dict[str, str]] = [
        {
            "label": "Arquivos / Registros",
            "value": f"{len(files_summary_df)} / {len(combined_df):,}",
            "sub": "Sem perda de dados",
        }
    ]
    v_cols = [
        c
        for c in ("VRMS(V) L1 AVG", "VRMS(V) L2 AVG", "VRMS(V) L3 AVG")
        if c in combined_df.columns
    ]
    if v_cols:
        v_vals = combined_df[v_cols]
        out_pct = 100.0 * float(
            ((v_vals < v_nom * 0.95) | (v_vals > v_nom * 1.05)).any(axis=1).mean()
        )
        cards.append(
            {
                "label": "Tensão Média (L1–L3)",
                "value": f"{float(v_vals.mean().mean()):.1f} V",
                "sub": f"Fora ±5%: {out_pct:.1f}%",
            }
        )
    if "P(kW) ALL AVG" in combined_df.columns:
        p_mean = float(combined_df["P(kW) ALL AVG"].mean())
        p_max = (
            float(combined_df["P(kW) ALL MAX"].max())
            if "P(kW) ALL MAX" in combined_df.columns
            else float(combined_df["P(kW) ALL AVG"].max())
        )
        cards.append(
            {
                "label": "Potência Ativa Média",
                "value": f"{p_mean:.2f} kW",
                "sub": f"Pico: {p_max:.2f} kW",
            }
        )
    if (
        "energy_kwh_delta" in files_summary_df.columns
        and files_summary_df["energy_kwh_delta"].notna().any()
    ):
        total_kwh = float(files_summary_df["energy_kwh_delta"].dropna().sum())
        cards.append(
            {
                "label": "Energia Medida (Δ)",
                "value": f"{total_kwh:,.2f} kWh",
                "sub": "Soma direta dos arquivos",
            }
        )
    if "TPF ALL AVG" in combined_df.columns and combined_df["TPF ALL AVG"].notna().any():
        tpf = combined_df["TPF ALL AVG"].dropna()
        pct_low = 100.0 * float((tpf.abs() < target_pf).mean())
        cards.append(
            {
                "label": "TPF Médio Medido",
                "value": f"{float(tpf.mean()):.3f}",
                "sub": f"|TPF| < {target_pf:.2f}: {pct_low:.1f}%",
            }
        )
    if "VNEG AVG" in combined_df.columns and combined_df["VNEG AVG"].notna().any():
        cards.append(
            {
                "label": "Desequilíbrio VNEG",
                "value": f"{float(combined_df['VNEG AVG'].mean()):.2f}%",
                "sub": f"Máx: {float(combined_df['VNEG AVG'].max()):.2f}%",
            }
        )
    return cards


def _df_to_html_table(df: pd.DataFrame) -> str:
    return (
        '<div class="table-wrap">'
        + df.to_html(classes="report-table", border=0, float_format=lambda x: f"{x:,.3f}")
        + "</div>"
    )


def build_full_html_report(
    combined_df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    v_nom: float = 220.0,
    target_pf: float = 0.92,
    show_band: bool = True,
    show_warning_band: bool = True,
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 800,
    include_plotlyjs: Any = "cdn",
) -> str:
    """Build one standalone, mobile-responsive HTML report containing all charts and tables."""
    segments = extract_file_segments(combined_df)
    kpis = _build_kpis(combined_df, files_summary_df, v_nom=v_nom, target_pf=target_pf)

    sections: list[tuple[str, str, list[go.Figure]]] = []

    sections.append(
        (
            "sec-arquivos",
            "📁 Arquivos & Frequência de Amostragem",
            [plot_files_timeline(files_summary_df)],
        )
    )

    v_figs: list[go.Figure] = []
    if any(f"VRMS(V) {p} AVG" in combined_df.columns for p in ("L1", "L2", "L3")):
        v_figs.append(
            plot_voltage_phases(
                combined_df,
                files_summary_df,
                segments,
                v_nom=v_nom,
                show_band=show_band,
                show_warning_band=show_warning_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if "VRMS(V) N AVG" in combined_df.columns:
        v_figs.append(
            plot_neutral_channels(
                combined_df,
                files_summary_df,
                segments,
                channel="V",
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if v_figs:
        sections.append(("sec-tensao", "⚡ Tensão RMS", v_figs))

    i_figs: list[go.Figure] = []
    if any(f"IRMS(A) {p} AVG" in combined_df.columns for p in ("L1", "L2", "L3")):
        i_figs.append(
            plot_current_phases(
                combined_df,
                files_summary_df,
                segments,
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if "IRMS(A) N AVG" in combined_df.columns:
        i_figs.append(
            plot_neutral_channels(
                combined_df,
                files_summary_df,
                segments,
                channel="I",
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if i_figs:
        sections.append(("sec-corrente", "🔌 Corrente RMS", i_figs))

    p_figs: list[go.Figure] = []
    if any(
        c in combined_df.columns for c in ("P(kW) ALL AVG", "S(kVA) ALL AVG", "Q(kvar) ALL AVG")
    ):
        p_figs.append(
            plot_power_totals(
                combined_df,
                files_summary_df,
                segments,
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    for metric in ("P(kW)", "S(kVA)", "Q(kvar)"):
        if any(f"{metric} {p} AVG" in combined_df.columns for p in ("L1", "L2", "L3")):
            p_figs.append(
                plot_power_by_phase(
                    combined_df,
                    files_summary_df,
                    segments,
                    metric=metric,
                    show_band=show_band,
                    compress_gaps=compress_gaps,
                    max_points_per_segment=max_points_per_segment,
                )
            )
    if any(c in combined_df.columns for c in ("Energy(kWh) ALL", "Energy(kVAh) ALL")):
        p_figs.append(
            plot_energy_measured(
                combined_df,
                files_summary_df,
                segments,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if p_figs:
        sections.append(("sec-potencia", "🔋 Potência & Energia Medida", p_figs))

    pf_figs: list[go.Figure] = []
    if "TPF ALL AVG" in combined_df.columns:
        pf_figs.append(
            plot_power_factor(
                combined_df,
                files_summary_df,
                segments,
                mode="ALL",
                target_pf=target_pf,
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if any(f"TPF {p} AVG" in combined_df.columns for p in ("L1", "L2", "L3")):
        pf_figs.append(
            plot_power_factor(
                combined_df,
                files_summary_df,
                segments,
                mode="TPF_PHASES",
                target_pf=target_pf,
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if any(f"DPF {p} AVG" in combined_df.columns for p in ("L1", "L2", "L3")):
        pf_figs.append(
            plot_power_factor(
                combined_df,
                files_summary_df,
                segments,
                mode="DPF_PHASES",
                target_pf=target_pf,
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if pf_figs:
        sections.append(("sec-fp", "📐 Fator de Potência Medido", pf_figs))

    bal_figs: list[go.Figure] = [plot_phase_balance_bar(combined_df)]
    if all(f"IRMS(A) {p} AVG" in combined_df.columns for p in ("L1", "L2", "L3")):
        bal_figs.append(
            plot_phase_share_timeseries(
                combined_df,
                files_summary_df,
                segments,
                metric="IRMS(A)",
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if any(c in combined_df.columns for c in ("VNEG AVG", "VZERO AVG")):
        bal_figs.append(
            plot_unbalance_metrics(
                combined_df,
                files_summary_df,
                segments,
                kind="V",
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if any(c in combined_df.columns for c in ("INEG AVG", "IZERO AVG")):
        bal_figs.append(
            plot_unbalance_metrics(
                combined_df,
                files_summary_df,
                segments,
                kind="I",
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    sections.append(("sec-balanco", "⚖️ Balanço de Fases & Desequilíbrio", bal_figs))

    qual_figs: list[go.Figure] = []
    if "FREQ AVG" in combined_df.columns:
        qual_figs.append(
            plot_frequency(
                combined_df,
                files_summary_df,
                segments,
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if any(f"VTHD {p} AVG" in combined_df.columns for p in ("L1", "L2", "L3")):
        qual_figs.append(
            plot_thd(
                combined_df,
                files_summary_df,
                segments,
                kind="V",
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if any(f"ITHD {p} AVG" in combined_df.columns for p in ("L1", "L2", "L3")):
        qual_figs.append(
            plot_thd(
                combined_df,
                files_summary_df,
                segments,
                kind="I",
                show_band=show_band,
                compress_gaps=compress_gaps,
                max_points_per_segment=max_points_per_segment,
            )
        )
    if qual_figs:
        sections.append(("sec-qualidade", "🌊 Qualidade & Frequência", qual_figs))

    # Render charts; load plotly.js only once on the very first figure
    plotlyjs_loaded = False
    rendered_sections: list[str] = []
    toc_links: list[str] = []

    for sec_id, sec_title, figs in sections:
        toc_links.append(f'<a href="#{sec_id}">{escape(sec_title)}</a>')
        chart_divs: list[str] = []
        for fig in figs:
            js_arg: Any = include_plotlyjs if not plotlyjs_loaded else False
            plotlyjs_loaded = True
            div_html = fig.to_html(
                full_html=False,
                include_plotlyjs=js_arg,
                config=MOBILE_PLOTLY_CONFIG,
            )
            chart_divs.append(f'<div class="chart-box">{div_html}</div>')
        rendered_sections.append(
            f'<div class="section" id="{sec_id}">'
            f"<h2>{escape(sec_title)}</h2>" + "\n".join(chart_divs) + "</div>"
        )

    toc_links.append('<a href="#sec-tabelas">📋 Tabelas & Estatísticas</a>')

    # Metadata & statistics tables
    meta_display = files_summary_df.rename(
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
    meta_cols = [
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
        if c in meta_display.columns
    ]
    tables_html = [f"<h3>Metadados por Arquivo</h3>{_df_to_html_table(meta_display[meta_cols])}"]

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
        "Potência, FP & Frequência": [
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
    for group_name, cols in stat_groups.items():
        if cols:
            desc = combined_df[cols].describe().T[["count", "mean", "std", "min", "50%", "max"]]
            tables_html.append(f"<h3>{escape(group_name)}</h3>{_df_to_html_table(desc)}")

    kpi_html = ['<div class="kpi-grid">']
    for k in kpis:
        sub = f'<div class="kpi-sub">{escape(k["sub"])}</div>' if k.get("sub") else ""
        kpi_html.append(
            f'<div class="kpi-card">'
            f'<div class="kpi-label">{escape(k["label"])}</div>'
            f'<div class="kpi-value">{escape(k["value"])}</div>'
            f"{sub}</div>"
        )
    kpi_html.append("</div>")

    now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Relatório Completo MAR722</title>
<style>{REPORT_CSS}</style>
</head>
<body>
<div class="container">
  <div class="header">
    <h1>⚡ Relatório Completo de Análise Elétrica — MAR722</h1>
    <p>Gerado em {escape(now_str)} · Tensão Nominal: {v_nom:.0f} V · FP Ref.: {target_pf:.2f}</p>
    <div class="toc">{"".join(toc_links)}</div>
  </div>
  {"".join(kpi_html)}
  {"".join(rendered_sections)}
  <div class="section" id="sec-tabelas">
    <h2>📋 Tabelas & Estatísticas Resumidas</h2>
    {"".join(tables_html)}
  </div>
</div>
</body>
</html>
"""
