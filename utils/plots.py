"""Plotly-white responsive chart builders for MAR722 electrical analysis."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go

PHASE_COLORS: dict[str, str] = {
    "L1": "#2563EB",
    "L2": "#D97706",
    "L3": "#059669",
    "N": "#7C3AED",
    "ALL": "#0F172A",
}

POWER_COLORS: dict[str, str] = {
    "P(kW)": "#2563EB",
    "S(kVA)": "#0F172A",
    "Q(kvar)": "#D97706",
    "Energy(kWh)": "#2563EB",
    "Energy(kVAh)": "#059669",
    "VNEG": "#DC2626",
    "VZERO": "#D97706",
    "INEG": "#DC2626",
    "IZERO": "#D97706",
    "FREQ": "#2563EB",
    "TPF ALL": "#2563EB",
}

MOBILE_PLOTLY_CONFIG: dict[str, Any] = {
    "responsive": True,
    "displaylogo": False,
    "scrollZoom": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"],
}


def hex_to_rgba(hex_color: str, alpha: float) -> str:
    """Convert #RRGGBB hex string to rgba(r, g, b, alpha)."""
    clean = hex_color.lstrip("#")
    if len(clean) != 6:
        return f"rgba(37, 99, 235, {alpha})"
    r = int(clean[0:2], 16)
    g = int(clean[2:4], 16)
    b = int(clean[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha})"


def format_fs_subtitle(files_summary_df: pd.DataFrame) -> str:
    """Format per-file sampling frequency and interval summary for chart subtitles."""
    if files_summary_df.empty:
        return ""
    parts: list[str] = []
    for _, row in files_summary_df.iterrows():
        fs_hz = float(row.get("fs_hz", 0.0) or 0.0)
        dt_s = float(row.get("dt_median_s", 0.0) or 0.0)
        name = str(row["name"])
        short_name = name if len(name) <= 18 else f"{name[:15]}..."
        if fs_hz > 0:
            parts.append(f"{short_name}: {fs_hz:.3g} Hz ({dt_s:.3g} s)")
        else:
            parts.append(f"{short_name}: n/d")
    return "Freq. amostragem — " + " | ".join(parts)


def apply_white_responsive_layout(
    fig: go.Figure,
    title: str,
    subtitle: str = "",
    ytitle: str = "",
    xtitle: str = "Data / Hora",
    height: int = 410,
    show_legend: bool = True,
) -> go.Figure:
    """Apply uniform plotly_white styling and phone-friendly responsive layout."""
    full_title = (
        f"<b>{title}</b><br><sup style='color:#64748b'>{subtitle}</sup>"
        if subtitle
        else f"<b>{title}</b>"
    )
    top_margin = (108 if show_legend else 78) if subtitle else (84 if show_legend else 54)
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        autosize=True,
        height=height,
        margin=dict(l=12, r=12, t=top_margin, b=52),
        title=dict(
            text=full_title,
            x=0.01,
            xanchor="left",
            y=0.98,
            yanchor="top",
            font=dict(size=15, color="#0F172A"),
        ),
        xaxis=dict(title=dict(text=xtitle, standoff=10)),
        yaxis=dict(title=dict(text=ytitle, standoff=8)),
        hovermode="x unified",
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            font=dict(size=11),
            bgcolor="rgba(255,255,255,0.9)",
        ),
        font=dict(color="#0F172A", size=12),
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor="#E2E8F0",
        zeroline=False,
        automargin=True,
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="#E2E8F0",
        zeroline=False,
        automargin=True,
    )
    return fig


def prepare_plot_df(
    df: pd.DataFrame,
    cols: list[str],
    max_points_per_segment: int | None = 1500,
    compress_gap_minutes: float | None = 15.0,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Decimate huge segments while preserving exact MIN/MAX envelopes and insert gap breaks.

    Returns:
        plot_df: Ready-to-plot DataFrame with NaN break rows at file/time discontinuities.
        rangebreaks: List of Plotly rangebreak dicts for large empty gaps.
    """
    if df.empty:
        return df, []

    keep_cols = ["TIME"] + [c for c in cols if c in df.columns]
    if "source_file" in df.columns:
        keep_cols.append("source_file")
    if "file_order" in df.columns:
        keep_cols.append("file_order")

    work = df[list(dict.fromkeys(keep_cols))].copy()
    work["TIME"] = pd.to_datetime(work["TIME"])

    if "source_file" not in work.columns:
        work["source_file"] = "Arquivo"

    file_changed = work["source_file"].ne(work["source_file"].shift())
    seg_ids = file_changed.cumsum()

    processed_segments: list[pd.DataFrame] = []
    numeric_cols = [c for c in cols if c in work.columns and pd.api.types.is_numeric_dtype(work[c])]

    for _, seg in work.groupby(seg_ids, sort=False):
        if max_points_per_segment and len(seg) > max_points_per_segment:
            bucket = (np.arange(len(seg)) * max_points_per_segment) // len(seg)
            agg_spec: dict[str, Any] = {"TIME": "first", "source_file": "first"}
            if "file_order" in seg.columns:
                agg_spec["file_order"] = "first"
            for col in numeric_cols:
                upper = col.upper()
                if upper.endswith(" MIN"):
                    agg_spec[col] = "min"
                elif upper.endswith(" MAX"):
                    agg_spec[col] = "max"
                else:
                    agg_spec[col] = "mean"
            seg_out = seg.groupby(bucket, sort=True).agg(agg_spec).reset_index(drop=True)
        else:
            seg_out = seg.reset_index(drop=True)
        processed_segments.append(seg_out)

    # Insert visual NaN break rows between segments and detect large time gaps
    rangebreaks: list[dict[str, Any]] = []
    combined_parts: list[pd.DataFrame] = []

    for idx, seg in enumerate(processed_segments):
        if idx > 0 and not seg.empty and not processed_segments[idx - 1].empty:
            prev_end = pd.Timestamp(processed_segments[idx - 1]["TIME"].iloc[-1])
            curr_start = pd.Timestamp(seg["TIME"].iloc[0])
            gap_min = (curr_start - prev_end).total_seconds() / 60.0

            if compress_gap_minutes is not None and gap_min > compress_gap_minutes:
                # Leave a small 1-minute visual margin around the compressed gap
                rb_start = prev_end + pd.Timedelta(seconds=30)
                rb_end = curr_start - pd.Timedelta(seconds=30)
                if rb_end > rb_start:
                    rangebreaks.append(dict(bounds=[rb_start.isoformat(), rb_end.isoformat()]))

            break_row = {c: np.nan for c in seg.columns}
            break_row["TIME"] = prev_end + (curr_start - prev_end) / 2
            break_row["source_file"] = seg["source_file"].iloc[0]
            combined_parts.append(pd.DataFrame([break_row]))

        combined_parts.append(seg)

    plot_df = pd.concat(combined_parts, ignore_index=True) if combined_parts else work
    return plot_df, rangebreaks


def add_file_separators(
    fig: go.Figure,
    segments: list[dict[str, Any]],
    show_first_label: bool = True,
) -> None:
    """Add dashed vertical file separator lines and staggered sampling-rate labels."""
    if not segments:
        return

    for idx, seg in enumerate(segments):
        ts = pd.Timestamp(seg["start_time"]).isoformat()
        fs_hz = float(seg.get("fs_hz", 0.0) or 0.0)
        file_order = int(seg.get("file_order", idx + 1))
        label = f"#{file_order} ({fs_hz:.3g} Hz)" if fs_hz > 0 else f"#{file_order}"

        if idx > 0:
            fig.add_shape(
                type="line",
                x0=ts,
                x1=ts,
                y0=0,
                y1=1,
                xref="x",
                yref="paper",
                line=dict(color="#64748B", width=1.5, dash="dash"),
            )

        if idx > 0 or show_first_label:
            # Stagger vertically inside top plot area so adjacent short files never overlap
            y_pos = 0.98 - 0.09 * (idx % 3)
            fig.add_annotation(
                x=ts,
                y=y_pos,
                xref="x",
                yref="paper",
                text=label,
                showarrow=False,
                xanchor="left",
                yanchor="top",
                font=dict(size=10, color="#334155"),
                bgcolor="rgba(255,255,255,0.85)",
                bordercolor="rgba(148,163,184,0.5)",
                borderwidth=1,
                borderpad=2,
            )


def add_avg_with_minmax_band(
    fig: go.Figure,
    df: pd.DataFrame,
    avg_col: str,
    label: str,
    color: str,
    unit: str = "",
    min_col: str | None = None,
    max_col: str | None = None,
    show_band: bool = True,
    band_alpha: float = 0.16,
    line_width: float = 2.0,
) -> None:
    """Plot an AVG curve with per-segment MIN-MAX shaded bands tied to the AVG legend."""
    if avg_col not in df.columns:
        return

    has_band = (
        show_band
        and min_col is not None
        and max_col is not None
        and min_col in df.columns
        and max_col in df.columns
    )

    x_vals = df["TIME"]
    unit_suffix = f" {unit}" if unit else ""

    if has_band and min_col and max_col:
        # Draw each contiguous non-NaN segment separately so tonexty never bridges gaps
        valid_mask = df[avg_col].notna() & df[min_col].notna() & df[max_col].notna()
        seg_id = (~valid_mask).cumsum()
        for _, seg in df[valid_mask].groupby(seg_id[valid_mask], sort=False):
            if seg.empty:
                continue
            fig.add_trace(
                go.Scatter(
                    x=seg["TIME"],
                    y=seg[max_col],
                    mode="lines",
                    line=dict(width=0),
                    legendgroup=label,
                    showlegend=False,
                    hoverinfo="skip",
                    name=f"{label} MAX",
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=seg["TIME"],
                    y=seg[min_col],
                    mode="lines",
                    line=dict(width=0),
                    fill="tonexty",
                    fillcolor=hex_to_rgba(color, band_alpha),
                    legendgroup=label,
                    showlegend=False,
                    hoverinfo="skip",
                    name=f"{label} MIN",
                )
            )

        customdata = np.column_stack([df[min_col].to_numpy(), df[max_col].to_numpy()])
        hovertemplate = (
            f"<b>{label}</b>: %{{y:.3f}}{unit_suffix} "
            f"(Min: %{{customdata[0]:.3f}} | Max: %{{customdata[1]:.3f}})<extra></extra>"
        )
    else:
        customdata = None
        hovertemplate = f"<b>{label}</b>: %{{y:.3f}}{unit_suffix}<extra></extra>"

    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=df[avg_col],
            mode="lines",
            name=label,
            legendgroup=label,
            showlegend=True,
            line=dict(color=color, width=line_width),
            customdata=customdata,
            hovertemplate=hovertemplate,
            connectgaps=False,
        )
    )


def _compute_time_moving_avg(df: pd.DataFrame, col: str, window_seconds: int) -> pd.Series:
    """Compute time-aware rolling mean per source_file so mixed sampling rates stay exact."""
    if window_seconds <= 0 or col not in df.columns:
        return pd.Series(dtype=float)

    result = pd.Series(np.nan, index=df.index, dtype=float)
    seg_col = df["source_file"] if "source_file" in df.columns else pd.Series("all", index=df.index)
    file_changed = seg_col.ne(seg_col.shift())
    for _, grp in df.groupby(file_changed.cumsum(), sort=False):
        valid = grp[grp[col].notna()]
        if valid.empty:
            continue
        indexed = pd.Series(valid[col].to_numpy(), index=pd.to_datetime(valid["TIME"]))
        rolled = indexed.rolling(f"{int(window_seconds)}s", min_periods=1).mean()
        result.loc[valid.index] = rolled.to_numpy()
    return result


def plot_files_timeline(files_summary_df: pd.DataFrame) -> go.Figure:
    """Plot a horizontal per-file timeline separated by horizontal dashed lines."""
    fig = go.Figure()
    if files_summary_df.empty:
        return apply_white_responsive_layout(fig, "Linha do Tempo dos Arquivos", show_legend=False)

    palette = ["#2563EB", "#059669", "#D97706", "#7C3AED", "#DC2626"]
    labels: list[str] = []

    for idx, row in files_summary_df.reset_index(drop=True).iterrows():
        name = str(row["name"])
        fs_hz = float(row.get("fs_hz", 0.0) or 0.0)
        dt_s = float(row.get("dt_median_s", 0.0) or 0.0)
        size = int(row.get("size", 0))
        y_label = f"{name} ({fs_hz:.3g} Hz | {dt_s:.3g}s)"
        labels.append(y_label)

        start = pd.Timestamp(row["start_date"])
        end = pd.Timestamp(row["end_date"])
        if end <= start:
            end = start + pd.Timedelta(seconds=30)

        color = palette[idx % len(palette)]
        fig.add_trace(
            go.Scatter(
                x=[start, end],
                y=[y_label, y_label],
                mode="lines+markers",
                line=dict(color=color, width=10),
                marker=dict(size=9, color=color),
                name=name,
                showlegend=False,
                hovertemplate=(
                    f"<b>{name}</b><br>"
                    f"Início: {start.strftime('%d/%m/%Y %H:%M:%S')}<br>"
                    f"Fim: {end.strftime('%d/%m/%Y %H:%M:%S')}<br>"
                    f"Amostras: {size:,}<br>"
                    f"Freq. Amostragem: {fs_hz:.4f} Hz (Δt = {dt_s:.2f} s)<extra></extra>"
                ),
            )
        )
        if idx > 0:
            fig.add_hline(y=idx - 0.5, line_dash="dash", line_width=1.2, line_color="#94A3B8")

    height = max(210, 75 * len(labels) + 110)
    apply_white_responsive_layout(
        fig,
        title="Arquivos Carregados & Frequência de Amostragem",
        subtitle=format_fs_subtitle(files_summary_df),
        ytitle="",
        xtitle="Linha do Tempo",
        height=height,
        show_legend=False,
    )
    fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(labels)))
    return fig


def plot_voltage_phases(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    v_nom: float = 220.0,
    phases: tuple[str, ...] = ("L1", "L2", "L3"),
    show_band: bool = True,
    show_warning_band: bool = True,
    ma_window_s: int = 0,
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
) -> go.Figure:
    """Plot phase RMS voltages with MIN-MAX shadow bands, compliance bands, and file separators."""
    cols: list[str] = []
    for p in phases:
        cols.extend([f"VRMS(V) {p} AVG", f"VRMS(V) {p} MIN", f"VRMS(V) {p} MAX"])

    plot_df, rangebreaks = prepare_plot_df(
        df,
        cols,
        max_points_per_segment=max_points_per_segment,
        compress_gap_minutes=15.0 if compress_gaps else None,
    )

    fig = go.Figure()

    # Voltage tolerance bands: +-5% (green) + optional warning dashed bounds (-9% / +7%)
    v_low_ok = v_nom * 0.95
    v_high_ok = v_nom * 1.05
    fig.add_hrect(
        y0=v_low_ok,
        y1=v_high_ok,
        fillcolor="rgba(34, 197, 94, 0.12)",
        line_width=0,
        layer="below",
    )
    fig.add_hline(y=v_nom, line_dash="dot", line_width=1.2, line_color="#16A34A")
    fig.add_hline(
        y=v_low_ok,
        line_dash="dash",
        line_width=1.2,
        line_color="#16A34A",
        annotation_text=f"-5% ({v_low_ok:.1f} V)",
        annotation_position="bottom right",
        annotation_font=dict(size=10, color="#15803D"),
    )
    fig.add_hline(
        y=v_high_ok,
        line_dash="dash",
        line_width=1.2,
        line_color="#16A34A",
        annotation_text=f"+5% ({v_high_ok:.1f} V)",
        annotation_position="top right",
        annotation_font=dict(size=10, color="#15803D"),
    )

    if show_warning_band:
        v_low_warn = v_nom * 0.91
        v_high_warn = v_nom * 1.07
        fig.add_hline(
            y=v_low_warn,
            line_dash="dash",
            line_width=1.0,
            line_color="#DC2626",
            annotation_text=f"Limite Inf. ({v_low_warn:.1f} V)",
            annotation_position="bottom right",
            annotation_font=dict(size=10, color="#B91C1C"),
        )
        fig.add_hline(
            y=v_high_warn,
            line_dash="dash",
            line_width=1.0,
            line_color="#DC2626",
            annotation_text=f"Limite Sup. ({v_high_warn:.1f} V)",
            annotation_position="top right",
            annotation_font=dict(size=10, color="#B91C1C"),
        )

    for p in phases:
        avg_col = f"VRMS(V) {p} AVG"
        add_avg_with_minmax_band(
            fig,
            plot_df,
            avg_col=avg_col,
            min_col=f"VRMS(V) {p} MIN",
            max_col=f"VRMS(V) {p} MAX",
            label=p,
            color=PHASE_COLORS.get(p, "#2563EB"),
            unit="V",
            show_band=show_band,
        )
        if ma_window_s > 0 and avg_col in plot_df.columns:
            ma = _compute_time_moving_avg(plot_df, avg_col, ma_window_s)
            fig.add_trace(
                go.Scatter(
                    x=plot_df["TIME"],
                    y=ma,
                    mode="lines",
                    name=f"{p} MM ({ma_window_s}s)",
                    legendgroup=p,
                    showlegend=False,
                    line=dict(color=PHASE_COLORS.get(p, "#2563EB"), width=1.5, dash="dot"),
                    connectgaps=False,
                    hoverinfo="skip",
                )
            )

    add_file_separators(fig, segments)
    apply_white_responsive_layout(
        fig,
        title=f"Tensão RMS por Fase (Nominal {v_nom:.0f} V · Banda ±5%)",
        subtitle=format_fs_subtitle(files_summary_df),
        ytitle="Tensão (V)",
        height=430,
    )
    if rangebreaks:
        fig.update_xaxes(rangebreaks=rangebreaks)
    return fig


def plot_single_band_series(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    series_specs: list[dict[str, str]],
    title: str,
    ytitle: str,
    unit: str = "",
    show_band: bool = True,
    hlines: list[dict[str, Any]] | None = None,
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
    height: int = 390,
) -> go.Figure:
    """Generic plotly_white chart supporting multiple AVG+MIN/MAX series and file dividers."""
    cols: list[str] = []
    for spec in series_specs:
        cols.append(spec["avg"])
        if spec.get("min"):
            cols.append(spec["min"])
        if spec.get("max"):
            cols.append(spec["max"])

    plot_df, rangebreaks = prepare_plot_df(
        df,
        cols,
        max_points_per_segment=max_points_per_segment,
        compress_gap_minutes=15.0 if compress_gaps else None,
    )

    fig = go.Figure()
    for spec in series_specs:
        add_avg_with_minmax_band(
            fig,
            plot_df,
            avg_col=spec["avg"],
            min_col=spec.get("min"),
            max_col=spec.get("max"),
            label=spec["label"],
            color=spec["color"],
            unit=unit,
            show_band=show_band,
        )

    for hl in hlines or []:
        fig.add_hline(
            y=hl["y"],
            line_dash=hl.get("dash", "dash"),
            line_width=hl.get("width", 1.2),
            line_color=hl.get("color", "#64748B"),
            annotation_text=hl.get("text", ""),
            annotation_position=hl.get("position", "top right"),
            annotation_font=dict(size=10, color=hl.get("color", "#475569")),
        )

    add_file_separators(fig, segments)
    apply_white_responsive_layout(
        fig,
        title=title,
        subtitle=format_fs_subtitle(files_summary_df),
        ytitle=ytitle,
        height=height,
    )
    if rangebreaks:
        fig.update_xaxes(rangebreaks=rangebreaks)
    return fig


def plot_current_phases(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    show_band: bool = True,
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
) -> go.Figure:
    """Plot IRMS(A) L1, L2, L3 with MIN-MAX shadow bands."""
    specs = [
        {
            "avg": f"IRMS(A) {p} AVG",
            "min": f"IRMS(A) {p} MIN",
            "max": f"IRMS(A) {p} MAX",
            "label": p,
            "color": PHASE_COLORS[p],
        }
        for p in ("L1", "L2", "L3")
        if f"IRMS(A) {p} AVG" in df.columns
    ]
    return plot_single_band_series(
        df,
        files_summary_df,
        segments,
        series_specs=specs,
        title="Corrente RMS por Fase (L1, L2, L3)",
        ytitle="Corrente (A)",
        unit="A",
        show_band=show_band,
        compress_gaps=compress_gaps,
        max_points_per_segment=max_points_per_segment,
        height=410,
    )


def plot_neutral_channels(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    channel: str = "I",
    show_band: bool = True,
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
) -> go.Figure:
    """Plot Neutral current IRMS(A) N or Neutral voltage VRMS(V) N."""
    if channel == "V":
        prefix, title, ytitle, unit = "VRMS(V) N", "Tensão de Neutro (VRMS N)", "Tensão (V)", "V"
    else:
        prefix, title, ytitle, unit = (
            "IRMS(A) N",
            "Corrente de Neutro (IRMS N)",
            "Corrente (A)",
            "A",
        )
    specs = [
        {
            "avg": f"{prefix} AVG",
            "min": f"{prefix} MIN",
            "max": f"{prefix} MAX",
            "label": "Neutro (N)",
            "color": PHASE_COLORS["N"],
        }
    ]
    return plot_single_band_series(
        df,
        files_summary_df,
        segments,
        series_specs=specs,
        title=title,
        ytitle=ytitle,
        unit=unit,
        show_band=show_band,
        compress_gaps=compress_gaps,
        max_points_per_segment=max_points_per_segment,
        height=340,
    )


def plot_power_totals(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    show_band: bool = True,
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
) -> go.Figure:
    """Plot measured P(kW) ALL, S(kVA) ALL, and Q(kvar) ALL with MIN-MAX shadow bands."""
    specs = [
        {
            "avg": "P(kW) ALL AVG",
            "min": "P(kW) ALL MIN",
            "max": "P(kW) ALL MAX",
            "label": "Ativa P (kW)",
            "color": POWER_COLORS["P(kW)"],
        },
        {
            "avg": "S(kVA) ALL AVG",
            "min": "S(kVA) ALL MIN",
            "max": "S(kVA) ALL MAX",
            "label": "Aparente S (kVA)",
            "color": POWER_COLORS["S(kVA)"],
        },
        {
            "avg": "Q(kvar) ALL AVG",
            "min": "Q(kvar) ALL MIN",
            "max": "Q(kvar) ALL MAX",
            "label": "Reativa Q (kvar)",
            "color": POWER_COLORS["Q(kvar)"],
        },
    ]
    specs = [s for s in specs if s["avg"] in df.columns]
    return plot_single_band_series(
        df,
        files_summary_df,
        segments,
        series_specs=specs,
        title="Potência Total (P, S, Q — Medida)",
        ytitle="Potência (kW / kVA / kvar)",
        show_band=show_band,
        hlines=[{"y": 0, "dash": "dash", "color": "#94A3B8", "text": ""}],
        compress_gaps=compress_gaps,
        max_points_per_segment=max_points_per_segment,
        height=410,
    )


def plot_power_by_phase(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    metric: str = "P(kW)",
    show_band: bool = True,
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
) -> go.Figure:
    """Plot per-phase measured power (P, S, or Q) across L1, L2, L3."""
    unit = metric.split("(")[-1].rstrip(")") if "(" in metric else ""
    specs = [
        {
            "avg": f"{metric} {p} AVG",
            "min": f"{metric} {p} MIN",
            "max": f"{metric} {p} MAX",
            "label": p,
            "color": PHASE_COLORS[p],
        }
        for p in ("L1", "L2", "L3")
        if f"{metric} {p} AVG" in df.columns
    ]
    return plot_single_band_series(
        df,
        files_summary_df,
        segments,
        series_specs=specs,
        title=f"{metric} por Fase (L1, L2, L3)",
        ytitle=metric,
        unit=unit,
        show_band=show_band,
        hlines=[{"y": 0, "dash": "dash", "color": "#94A3B8", "text": ""}],
        compress_gaps=compress_gaps,
        max_points_per_segment=max_points_per_segment,
        height=390,
    )


def plot_energy_measured(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
) -> go.Figure:
    """Plot directly measured Energy(kWh) ALL and Energy(kVAh) ALL from the meter."""
    specs = []
    if "Energy(kWh) ALL" in df.columns:
        specs.append(
            {
                "avg": "Energy(kWh) ALL",
                "label": "Energia Ativa (kWh)",
                "color": POWER_COLORS["Energy(kWh)"],
            }
        )
    if "Energy(kVAh) ALL" in df.columns:
        specs.append(
            {
                "avg": "Energy(kVAh) ALL",
                "label": "Energia Aparente (kVAh)",
                "color": POWER_COLORS["Energy(kVAh)"],
            }
        )
    return plot_single_band_series(
        df,
        files_summary_df,
        segments,
        series_specs=specs,
        title="Energia Acumulada Medida (kWh & kVAh)",
        ytitle="Energia (kWh / kVAh)",
        show_band=False,
        compress_gaps=compress_gaps,
        max_points_per_segment=max_points_per_segment,
        height=370,
    )


def plot_power_factor(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    mode: str = "ALL",
    target_pf: float = 0.92,
    show_band: bool = True,
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
) -> go.Figure:
    """Plot measured True Power Factor (TPF) or Displacement Power Factor (DPF)."""
    specs: list[dict[str, str]] = []
    has_neg = False

    if mode == "ALL":
        if "TPF ALL AVG" in df.columns:
            has_neg = bool((df["TPF ALL AVG"] < 0).any())
            specs.append(
                {
                    "avg": "TPF ALL AVG",
                    "min": "TPF ALL MIN",
                    "max": "TPF ALL MAX",
                    "label": "TPF Total",
                    "color": POWER_COLORS["TPF ALL"],
                }
            )
    elif mode == "TPF_PHASES":
        for p in ("L1", "L2", "L3"):
            col = f"TPF {p} AVG"
            if col in df.columns:
                has_neg = has_neg or bool((df[col] < 0).any())
                specs.append(
                    {
                        "avg": col,
                        "min": f"TPF {p} MIN",
                        "max": f"TPF {p} MAX",
                        "label": f"TPF {p}",
                        "color": PHASE_COLORS[p],
                    }
                )
    elif mode == "DPF_PHASES":
        for p in ("L1", "L2", "L3"):
            col = f"DPF {p} AVG"
            if col in df.columns:
                has_neg = has_neg or bool((df[col] < 0).any())
                specs.append(
                    {
                        "avg": col,
                        "min": f"DPF {p} MIN",
                        "max": f"DPF {p} MAX",
                        "label": f"DPF {p}",
                        "color": PHASE_COLORS[p],
                    }
                )

    hlines: list[dict[str, Any]] = [
        {
            "y": target_pf,
            "dash": "dash",
            "color": "#16A34A",
            "text": f"Ref. {target_pf:.2f}",
            "position": "top right",
        },
        {"y": 0.0, "dash": "dot", "color": "#94A3B8", "text": ""},
    ]
    if has_neg:
        hlines.append(
            {
                "y": -target_pf,
                "dash": "dash",
                "color": "#DC2626",
                "text": f"Ref. -{target_pf:.2f}",
                "position": "bottom right",
            }
        )

    title_map = {
        "ALL": "Fator de Potência Real Medido (TPF Total)",
        "TPF_PHASES": "Fator de Potência Real por Fase (TPF L1, L2, L3)",
        "DPF_PHASES": "Fator de Potência de Deslocamento por Fase (DPF L1, L2, L3)",
    }

    fig = plot_single_band_series(
        df,
        files_summary_df,
        segments,
        series_specs=specs,
        title=title_map.get(mode, "Fator de Potência Medido"),
        ytitle="Fator de Potência (-1 a 1)",
        show_band=show_band,
        hlines=hlines,
        compress_gaps=compress_gaps,
        max_points_per_segment=max_points_per_segment,
        height=400,
    )
    fig.update_yaxes(range=[-1.08, 1.08] if has_neg else [-0.05, 1.08])
    return fig


def plot_phase_balance_bar(df: pd.DataFrame) -> go.Figure:
    """Plot stacked 100% phase load distribution (P, S, I) with measured TPF annotation."""
    metrics = [
        ("P(kW)", "|P| (kW)" if (df.get("P(kW) ALL AVG", pd.Series([1])) < 0).any() else "P (kW)"),
        ("S(kVA)", "S (kVA)"),
        ("IRMS(A)", "IRMS (A)"),
    ]

    x_labels: list[str] = []
    shares: dict[str, list[float]] = {"L1": [], "L2": [], "L3": []}

    for prefix, x_name in metrics:
        cols = [f"{prefix} L1 AVG", f"{prefix} L2 AVG", f"{prefix} L3 AVG"]
        if not all(c in df.columns for c in cols):
            continue
        vals = df[cols].abs().to_numpy(dtype=float)
        total = np.sum(vals, axis=1, keepdims=True)
        total[total == 0] = np.nan
        pct = 100.0 * (vals / total)
        x_labels.append(x_name)
        shares["L1"].append(float(np.nanmean(pct[:, 0])))
        shares["L2"].append(float(np.nanmean(pct[:, 1])))
        shares["L3"].append(float(np.nanmean(pct[:, 2])))

    fig = go.Figure()
    for phase in ("L1", "L2", "L3"):
        if x_labels:
            fig.add_trace(
                go.Bar(
                    x=x_labels,
                    y=shares[phase],
                    name=phase,
                    marker_color=PHASE_COLORS[phase],
                    text=[f"{v:.1f}%" for v in shares[phase]],
                    textposition="inside",
                    insidetextanchor="middle",
                    hovertemplate=f"<b>{phase}</b>: %{{y:.1f}}%<extra></extra>",
                )
            )

    fig.add_hline(y=33.33, line_dash="dash", line_width=1.1, line_color="#475569")
    fig.add_hline(y=66.67, line_dash="dash", line_width=1.1, line_color="#475569")

    tpf_text = ""
    if "TPF ALL AVG" in df.columns and df["TPF ALL AVG"].notna().any():
        mean_tpf = float(df["TPF ALL AVG"].mean())
        tpf_text = f"TPF médio medido: {mean_tpf:.3f}"

    apply_white_responsive_layout(
        fig,
        title="Balanço de Fases Médio (L1, L2, L3)",
        subtitle=tpf_text,
        ytitle="Participação (%)",
        xtitle="Grandeza",
        height=390,
    )
    fig.update_layout(barmode="stack", hovermode="x")
    fig.update_yaxes(range=[0, 102])
    return fig


def plot_phase_share_timeseries(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    metric: str = "IRMS(A)",
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
) -> go.Figure:
    """Plot phase load share (%) over time using 100% stacked area."""
    cols = [f"{metric} {p} AVG" for p in ("L1", "L2", "L3")]
    if not all(c in df.columns for c in cols):
        return apply_white_responsive_layout(
            go.Figure(), f"Distribuição Temporal por Fase ({metric})"
        )

    plot_df, rangebreaks = prepare_plot_df(
        df,
        cols,
        max_points_per_segment=max_points_per_segment,
        compress_gap_minutes=15.0 if compress_gaps else None,
    )

    vals = plot_df[cols].abs().to_numpy(dtype=float)
    totals = np.sum(vals, axis=1, keepdims=True)
    totals[totals == 0] = np.nan
    pct = 100.0 * (vals / totals)

    fig = go.Figure()
    for idx, phase in enumerate(("L1", "L2", "L3")):
        fig.add_trace(
            go.Scatter(
                x=plot_df["TIME"],
                y=pct[:, idx],
                mode="lines",
                name=phase,
                stackgroup="one",
                line=dict(width=0.8, color=PHASE_COLORS[phase]),
                fillcolor=hex_to_rgba(PHASE_COLORS[phase], 0.55),
                hovertemplate=f"<b>{phase}</b>: %{{y:.1f}}%<extra></extra>",
            )
        )

    fig.add_hline(y=33.33, line_dash="dash", line_width=1.0, line_color="#0F172A")
    fig.add_hline(y=66.67, line_dash="dash", line_width=1.0, line_color="#0F172A")
    add_file_separators(fig, segments)

    apply_white_responsive_layout(
        fig,
        title=f"Participação das Fases ao Longo do Tempo ({metric})",
        subtitle=format_fs_subtitle(files_summary_df),
        ytitle="Participação (%)",
        height=390,
    )
    fig.update_yaxes(range=[0, 100])
    if rangebreaks:
        fig.update_xaxes(rangebreaks=rangebreaks)
    return fig


def plot_unbalance_metrics(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    kind: str = "V",
    show_band: bool = True,
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
) -> go.Figure:
    """Plot measured sequence unbalance (VNEG/VZERO or INEG/IZERO) with MIN-MAX bands."""
    if kind == "V":
        specs = [
            {
                "avg": "VNEG AVG",
                "min": "VNEG MIN",
                "max": "VNEG MAX",
                "label": "Desequilíbrio Negativo (VNEG)",
                "color": POWER_COLORS["VNEG"],
            },
            {
                "avg": "VZERO AVG",
                "min": "VZERO MIN",
                "max": "VZERO MAX",
                "label": "Desequilíbrio Zero (VZERO)",
                "color": POWER_COLORS["VZERO"],
            },
        ]
        title = "Desequilíbrio de Tensão Medido (VNEG & VZERO)"
        hlines = [
            {
                "y": 2.0,
                "dash": "dash",
                "color": "#DC2626",
                "text": "Limite IEC/PRODIST (2%)",
                "position": "top right",
            }
        ]
    else:
        specs = [
            {
                "avg": "INEG AVG",
                "min": "INEG MIN",
                "max": "INEG MAX",
                "label": "Desequilíbrio Negativo (INEG)",
                "color": POWER_COLORS["INEG"],
            },
            {
                "avg": "IZERO AVG",
                "min": "IZERO MIN",
                "max": "IZERO MAX",
                "label": "Desequilíbrio Zero (IZERO)",
                "color": POWER_COLORS["IZERO"],
            },
        ]
        title = "Desequilíbrio de Corrente Medido (INEG & IZERO)"
        hlines = []

    specs = [s for s in specs if s["avg"] in df.columns]
    return plot_single_band_series(
        df,
        files_summary_df,
        segments,
        series_specs=specs,
        title=title,
        ytitle="Desequilíbrio (%)",
        unit="%",
        show_band=show_band,
        hlines=hlines,
        compress_gaps=compress_gaps,
        max_points_per_segment=max_points_per_segment,
        height=380,
    )


def plot_frequency(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    show_band: bool = True,
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
) -> go.Figure:
    """Plot measured grid frequency (FREQ AVG/MIN/MAX) around 60 Hz."""
    specs = [
        {
            "avg": "FREQ AVG",
            "min": "FREQ MIN",
            "max": "FREQ MAX",
            "label": "Frequência da Rede",
            "color": POWER_COLORS["FREQ"],
        }
    ]
    hlines = [
        {"y": 60.0, "dash": "dot", "color": "#16A34A", "text": "60.0 Hz", "position": "top right"},
        {
            "y": 59.5,
            "dash": "dash",
            "color": "#DC2626",
            "text": "59.5 Hz",
            "position": "bottom right",
        },
        {"y": 60.5, "dash": "dash", "color": "#DC2626", "text": "60.5 Hz", "position": "top right"},
    ]
    return plot_single_band_series(
        df,
        files_summary_df,
        segments,
        series_specs=specs,
        title="Frequência da Rede Elétrica (FREQ)",
        ytitle="Frequência (Hz)",
        unit="Hz",
        show_band=show_band,
        hlines=hlines,
        compress_gaps=compress_gaps,
        max_points_per_segment=max_points_per_segment,
        height=360,
    )


def plot_thd(
    df: pd.DataFrame,
    files_summary_df: pd.DataFrame,
    segments: list[dict[str, Any]],
    kind: str = "V",
    show_band: bool = True,
    compress_gaps: bool = True,
    max_points_per_segment: int | None = 1500,
) -> go.Figure:
    """Plot measured Total Harmonic Distortion (VTHD or ITHD) per phase."""
    prefix = "VTHD" if kind == "V" else "ITHD"
    title = (
        "Distorção Harmônica Total de Tensão (VTHD)"
        if kind == "V"
        else "Distorção Harmônica Total de Corrente (ITHD)"
    )
    specs = [
        {
            "avg": f"{prefix} {p} AVG",
            "min": f"{prefix} {p} MIN",
            "max": f"{prefix} {p} MAX",
            "label": p,
            "color": PHASE_COLORS[p],
        }
        for p in ("L1", "L2", "L3")
        if f"{prefix} {p} AVG" in df.columns
    ]
    hlines = (
        [{"y": 5.0, "dash": "dash", "color": "#DC2626", "text": "Ref. 5%", "position": "top right"}]
        if kind == "V"
        else []
    )
    return plot_single_band_series(
        df,
        files_summary_df,
        segments,
        series_specs=specs,
        title=title,
        ytitle="THD (%)",
        unit="%",
        show_band=show_band,
        hlines=hlines,
        compress_gaps=compress_gaps,
        max_points_per_segment=max_points_per_segment,
        height=380,
    )
