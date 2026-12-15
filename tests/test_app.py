"""Unit and integration tests for MAR722 data loading and plotly_white charts."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from desktop_runner import run_folder_report
from utils.data_loader import (
    combine_files_data,
    combine_folder_csvs,
    extract_file_segments,
    is_ignored_column,
    process_csv_bytes,
)
from utils.plots import (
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


def _make_synthetic_csv(
    start: str,
    periods: int,
    freq: str,
    v_base: float = 220.0,
    p_sign: float = 1.0,
    include_harmonics: bool = True,
) -> bytes:
    times = pd.date_range(start=start, periods=periods, freq=freq)
    rng = np.random.default_rng(42)
    df = pd.DataFrame(
        {
            "TIME": times.strftime("%Y/%m/%d  %H:%M:%S"),
            "VRMS(V) L1 AVG": v_base + rng.normal(0, 1.5, periods),
            "VRMS(V) L1 MAX": v_base + 3.0,
            "VRMS(V) L1 MIN": v_base - 3.0,
            "VRMS(V) L2 AVG": v_base + 0.5 + rng.normal(0, 1.0, periods),
            "VRMS(V) L2 MAX": v_base + 3.5,
            "VRMS(V) L2 MIN": v_base - 2.5,
            "VRMS(V) L3 AVG": v_base - 0.5 + rng.normal(0, 1.0, periods),
            "VRMS(V) L3 MAX": v_base + 2.5,
            "VRMS(V) L3 MIN": v_base - 3.5,
            "VRMS(V) N AVG": np.full(periods, 0.35),
            "VRMS(V) N MAX": np.full(periods, 0.45),
            "VRMS(V) N MIN": np.full(periods, 0.25),
            "IRMS(A) L1 AVG": np.linspace(80, 120, periods),
            "IRMS(A) L1 MAX": np.linspace(85, 130, periods),
            "IRMS(A) L1 MIN": np.linspace(75, 110, periods),
            "IRMS(A) L2 AVG": np.linspace(70, 110, periods),
            "IRMS(A) L2 MAX": np.linspace(75, 118, periods),
            "IRMS(A) L2 MIN": np.linspace(65, 102, periods),
            "IRMS(A) L3 AVG": np.linspace(90, 130, periods),
            "IRMS(A) L3 MAX": np.linspace(95, 138, periods),
            "IRMS(A) L3 MIN": np.linspace(85, 122, periods),
            "IRMS(A) N AVG": np.full(periods, 5.0),
            "IRMS(A) N MAX": np.full(periods, 8.0),
            "IRMS(A) N MIN": np.full(periods, 2.0),
            "P(kW) L1 AVG": p_sign * np.linspace(15, 25, periods),
            "P(kW) L1 MAX": p_sign * np.linspace(16, 27, periods),
            "P(kW) L1 MIN": p_sign * np.linspace(14, 23, periods),
            "P(kW) L2 AVG": p_sign * np.linspace(14, 24, periods),
            "P(kW) L2 MAX": p_sign * np.linspace(15, 26, periods),
            "P(kW) L2 MIN": p_sign * np.linspace(13, 22, periods),
            "P(kW) L3 AVG": p_sign * np.linspace(16, 26, periods),
            "P(kW) L3 MAX": p_sign * np.linspace(17, 28, periods),
            "P(kW) L3 MIN": p_sign * np.linspace(15, 24, periods),
            "P(kW) ALL AVG": p_sign * np.linspace(45, 75, periods),
            "P(kW) ALL MAX": p_sign * np.linspace(48, 80, periods),
            "P(kW) ALL MIN": p_sign * np.linspace(42, 70, periods),
            "S(kVA) L1 AVG": np.linspace(20, 30, periods),
            "S(kVA) L2 AVG": np.linspace(19, 29, periods),
            "S(kVA) L3 AVG": np.linspace(21, 31, periods),
            "S(kVA) ALL AVG": np.linspace(60, 90, periods),
            "S(kVA) ALL MAX": np.linspace(64, 95, periods),
            "S(kVA) ALL MIN": np.linspace(56, 85, periods),
            "Q(kvar) ALL AVG": np.linspace(10, 20, periods),
            "Q(kvar) ALL MAX": np.linspace(12, 23, periods),
            "Q(kvar) ALL MIN": np.linspace(8, 17, periods),
            "TPF ALL AVG": p_sign * np.linspace(0.75, 0.94, periods),
            "TPF ALL MAX": p_sign * np.linspace(0.78, 0.96, periods),
            "TPF ALL MIN": p_sign * np.linspace(0.70, 0.90, periods),
            "TPF L1 AVG": p_sign * np.full(periods, 0.88),
            "DPF L1 AVG": p_sign * np.full(periods, 0.90),
            "VNEG AVG": np.full(periods, 0.5),
            "VNEG MAX": np.full(periods, 0.7),
            "VNEG MIN": np.full(periods, 0.3),
            "VZERO AVG": np.full(periods, 0.4),
            "VZERO MAX": np.full(periods, 0.6),
            "VZERO MIN": np.full(periods, 0.2),
            "INEG AVG": np.full(periods, 12.0),
            "INEG MAX": np.full(periods, 15.0),
            "INEG MIN": np.full(periods, 9.0),
            "IZERO AVG": np.full(periods, 18.0),
            "IZERO MAX": np.full(periods, 22.0),
            "IZERO MIN": np.full(periods, 14.0),
            "VTHD L1 AVG": np.full(periods, 3.2),
            "VTHD L1 MAX": np.full(periods, 3.8),
            "VTHD L1 MIN": np.full(periods, 2.8),
            "ITHD L1 AVG": np.full(periods, 15.0),
            "ITHD L1 MAX": np.full(periods, 18.0),
            "ITHD L1 MIN": np.full(periods, 12.0),
            "Energy(kWh) ALL": p_sign * np.linspace(1.0, 50.0, periods),
            "Energy(kVAh) ALL": np.linspace(1.5, 65.0, periods),
            "FREQ AVG": np.full(periods, 60.0),
            "FREQ MAX": np.full(periods, 60.05),
            "FREQ MIN": np.full(periods, 59.95),
        }
    )
    if include_harmonics:
        df["VHarmonic(V) L1 1'th AVG"] = 220.0
        df["VHarmonic L1 2'th AVG"] = 0.5
        df["VInterHarmonic L1 1'th AVG"] = 0.1
        df["IInterHarmonic L1 1'th AVG"] = 0.2
        df["Unnamed: 999"] = np.nan
    return df.to_csv(index=False).encode("utf-8")


def test_ignored_column_detection() -> None:
    assert is_ignored_column("VHarmonic(V) L1 1'th AVG")
    assert is_ignored_column("VInterHarmonic L2 10'th MAX")
    assert is_ignored_column("IInterHarmonic N 50'th MIN")
    assert is_ignored_column("Unnamed: 1977")
    assert not is_ignored_column("VRMS(V) L1 AVG")
    assert not is_ignored_column("TPF ALL AVG")
    assert not is_ignored_column("TIME")


def test_process_and_combine_multi_frequency_zero_loss() -> None:
    b1 = _make_synthetic_csv("2026-11-28 09:00:00", periods=10, freq="30s", p_sign=-1.0)
    b2 = _make_synthetic_csv("2026-11-28 09:10:00", periods=120, freq="1s", p_sign=1.0)

    r1 = process_csv_bytes(b1, "file_30s.csv")
    r2 = process_csv_bytes(b2, "file_1s.csv")

    assert r1["valid"] and r2["valid"]
    assert r1["dt_median_s"] == pytest.approx(30.0)
    assert r1["fs_hz"] == pytest.approx(1.0 / 30.0)
    assert r2["dt_median_s"] == pytest.approx(1.0)
    assert r2["fs_hz"] == pytest.approx(1.0)
    assert r1["energy_kwh_delta"] == pytest.approx(-49.0)
    assert r2["energy_kwh_delta"] == pytest.approx(49.0)

    combined_df, summary_df = combine_files_data({"a": r1, "b": r2})

    # Zero row loss and harmonic columns stripped
    assert len(combined_df) == 130
    assert not any("harmonic" in c.lower() for c in combined_df.columns)
    assert not any(c.lower().startswith("unnamed") for c in combined_df.columns)
    assert len(summary_df) == 2

    segments = extract_file_segments(combined_df)
    assert [s["name"] for s in segments] == ["file_30s.csv", "file_1s.csv"]


def test_all_charts_plotly_white_bands_and_separators() -> None:
    b1 = _make_synthetic_csv("2026-11-28 09:00:00", periods=10, freq="30s", p_sign=-1.0)
    b2 = _make_synthetic_csv("2026-12-08 10:00:00", periods=25, freq="10s", p_sign=1.0)
    combined_df, summary_df = combine_files_data(
        {"a": process_csv_bytes(b1, "part1.csv"), "b": process_csv_bytes(b2, "part2.csv")}
    )
    segments = extract_file_segments(combined_df)

    fig_tl = plot_files_timeline(summary_df)
    assert fig_tl.layout.paper_bgcolor == "#FFFFFF"
    # Horizontal dashed separator between the 2 file rows
    assert len(fig_tl.layout.shapes) >= 1

    fig_v = plot_voltage_phases(combined_df, summary_df, segments, v_nom=220.0, ma_window_s=60)
    assert fig_v.layout.paper_bgcolor == "#FFFFFF"
    assert fig_v.layout.autosize is True
    assert "Freq. amostragem" in fig_v.layout.title.text
    # Check legendgroup links MIN/MAX shadow traces (showlegend=False) with AVG (showlegend=True)
    l1_traces = [tr for tr in fig_v.data if getattr(tr, "legendgroup", None) == "L1"]
    assert sum(1 for tr in l1_traces if tr.showlegend is True) == 1
    assert sum(1 for tr in l1_traces if tr.showlegend is False) >= 2
    # Legend positioned at top above plot so it never overlaps X-axis title
    assert float(fig_v.layout.legend.y) >= 1.0
    # Must contain vertical dashed file separator + horizontal voltage band shapes
    assert len(fig_v.layout.shapes) >= 5

    figs = [
        plot_neutral_channels(combined_df, summary_df, segments, channel="V"),
        plot_current_phases(combined_df, summary_df, segments),
        plot_neutral_channels(combined_df, summary_df, segments, channel="I"),
        plot_power_totals(combined_df, summary_df, segments),
        plot_power_by_phase(combined_df, summary_df, segments, metric="S(kVA)"),
        plot_energy_measured(combined_df, summary_df, segments),
        plot_power_factor(combined_df, summary_df, segments, mode="ALL"),
        plot_power_factor(combined_df, summary_df, segments, mode="DPF_PHASES"),
        plot_phase_balance_bar(combined_df),
        plot_phase_share_timeseries(combined_df, summary_df, segments),
        plot_unbalance_metrics(combined_df, summary_df, segments, kind="V"),
        plot_unbalance_metrics(combined_df, summary_df, segments, kind="I"),
        plot_frequency(combined_df, summary_df, segments),
        plot_thd(combined_df, summary_df, segments, kind="V"),
        plot_thd(combined_df, summary_df, segments, kind="I"),
    ]
    for fig in figs:
        assert fig.layout.paper_bgcolor == "#FFFFFF"
        assert fig.layout.plot_bgcolor == "#FFFFFF"
        assert fig.layout.autosize is True
        assert len(fig.data) >= 1


def test_full_html_report_and_folder_runner(tmp_path: Path) -> None:
    (tmp_path / "f1.csv").write_bytes(
        _make_synthetic_csv("2026-11-28 09:00:00", periods=10, freq="30s", p_sign=-1.0)
    )
    (tmp_path / "f2.csv").write_bytes(
        _make_synthetic_csv("2026-11-28 09:10:00", periods=30, freq="1s", p_sign=1.0)
    )

    combined_df, summary_df, skipped = combine_folder_csvs(tmp_path)
    assert not skipped
    assert len(combined_df) == 40
    assert len(summary_df) == 2

    html_str = build_full_html_report(combined_df, summary_df, include_plotlyjs="cdn")
    assert "Relatório Completo de Análise Elétrica" in html_str
    assert "Tensão RMS" in html_str
    assert "Fator de Potência Medido" in html_str
    assert "Balanço de Fases" in html_str

    out_path = run_folder_report(
        folder=tmp_path,
        v_nom=220.0,
        open_browser=False,
    )
    assert out_path.exists()
    assert out_path.stat().st_size > 10_000


def test_real_old_exemple_files_if_present() -> None:
    old_dir = Path("old/exemple")
    ebm_files = [old_dir / "EBM 1.csv", old_dir / "EBM 2.csv", old_dir / "EBM 3.csv"]
    if not all(p.exists() for p in ebm_files):
        pytest.skip("old/exemple CSVs not present in workspace")

    files_data = {p.name: process_csv_bytes(p.read_bytes(), p.name) for p in ebm_files}
    combined_df, summary_df = combine_files_data(files_data)

    assert len(combined_df) == 16 + 7055 + 17023
    assert len(summary_df) == 3
    assert summary_df.loc[0, "dt_median_s"] == pytest.approx(30.0)
    assert summary_df.loc[1, "dt_median_s"] == pytest.approx(1.0)
    assert summary_df.loc[2, "dt_median_s"] == pytest.approx(30.0)
