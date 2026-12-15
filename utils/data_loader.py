"""CSV ingestion, validation, and multi-sampling-frequency concatenation for MAR722 data."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

STANDARD_VOLTAGES = (127, 220, 380, 440)

# Limites recomendados para o aplicativo online (Streamlit Cloud ~1 GB RAM)
ONLINE_MAX_FILES = 5
ONLINE_MAX_FILE_MB = 300
ONLINE_MAX_TOTAL_ROWS = 150_000


def is_ignored_column(col_name: str) -> bool:
    """Return True for harmonic, interharmonic, or unnamed trailing columns."""
    clean = str(col_name).strip()
    lower = clean.lower()
    return not clean or "harmonic" in lower or lower.startswith("unnamed")


def detect_delimiter_from_sample(sample: bytes) -> str:
    """Detect CSV delimiter from the header line without scanning the whole file."""
    try:
        header_line = sample.decode("utf-8", errors="ignore").splitlines()[0]
    except IndexError:
        return ","

    candidates = {sep: header_line.count(sep) for sep in (",", "\t", ";")}
    best_sep, best_count = max(candidates.items(), key=lambda item: item[1])
    return best_sep if best_count > 0 else ","


def detect_delimiter(raw_bytes: bytes) -> str:
    """Detect CSV delimiter from raw bytes."""
    return detect_delimiter_from_sample(raw_bytes[:16384])


def read_csv_filtered(raw_bytes: bytes) -> pd.DataFrame:
    """Read a MAR722 CSV from bytes, skipping harmonic and unnamed columns."""
    sep = detect_delimiter(raw_bytes)
    df = pd.read_csv(
        io.BytesIO(raw_bytes),
        sep=sep,
        usecols=lambda col: not is_ignored_column(str(col)),
        low_memory=False,
    )
    df.columns = df.columns.str.strip()
    return df


def read_csv_path_filtered(csv_path: Path) -> pd.DataFrame:
    """Stream-read a MAR722 CSV directly from disk, skipping harmonic columns."""
    with csv_path.open("rb") as fh:
        sample = fh.read(16384)
    sep = detect_delimiter_from_sample(sample)
    df = pd.read_csv(
        csv_path,
        sep=sep,
        usecols=lambda col: not is_ignored_column(str(col)),
        low_memory=False,
    )
    df.columns = df.columns.str.strip()
    return df


def find_time_column(columns: pd.Index | list[str]) -> str | None:
    """Locate the timestamp column (typically 'TIME')."""
    for col in columns:
        if str(col).strip().upper() == "TIME":
            return str(col)
    for col in columns:
        if "TIME" in str(col).upper():
            return str(col)
    return None


def validate_csv(df: pd.DataFrame, filename: str) -> tuple[bool, list[str], list[str]]:
    """Validate that a parsed CSV contains required timestamp and electrical columns."""
    errors: list[str] = []
    warnings: list[str] = []

    if df.empty:
        errors.append(f"O arquivo '{filename}' está vazio.")
        return False, errors, warnings

    df.columns = df.columns.str.strip()
    time_col = find_time_column(df.columns)

    if time_col is None:
        errors.append("Coluna 'TIME' não encontrada.")
    else:
        parsed = pd.to_datetime(df[time_col], errors="coerce")
        if parsed.notna().sum() == 0:
            errors.append("Coluna 'TIME' não está em formato de data/hora válido.")
        elif parsed.isna().any():
            n_bad = int(parsed.isna().sum())
            warnings.append(f"{n_bad} registro(s) com timestamp inválido serão ignorados.")

    upper_cols = [str(c).upper() for c in df.columns]
    if not any("VRMS" in c for c in upper_cols):
        warnings.append("Nenhuma coluna de tensão (VRMS) encontrada.")
    if not any("IRMS" in c for c in upper_cols):
        warnings.append("Nenhuma coluna de corrente (IRMS) encontrada.")
    if not any("P(KW)" in c for c in upper_cols):
        warnings.append("Nenhuma coluna de potência (P(kW)) encontrada.")

    numeric_cols = df.select_dtypes(include=[np.number]).columns
    if len(numeric_cols) == 0:
        errors.append("Nenhuma coluna numérica encontrada.")

    return len(errors) == 0, errors, warnings


def suggest_nominal_voltage(df: pd.DataFrame) -> int:
    """Infer nearest standard nominal voltage from L1/L2/L3 VRMS AVG medians."""
    v_cols = [c for c in ("VRMS(V) L1 AVG", "VRMS(V) L2 AVG", "VRMS(V) L3 AVG") if c in df.columns]
    if not v_cols:
        return 220
    medians = [float(df[c].median()) for c in v_cols if df[c].notna().any()]
    if not medians:
        return 220
    avg_v = float(np.mean(medians))
    return min(STANDARD_VOLTAGES, key=lambda v: abs(v - avg_v))


def compute_file_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """Compute per-file sampling rate, interval, energy deltas, and summary metrics."""
    t_sorted = pd.to_datetime(df["TIME"]).sort_values()
    dt = t_sorted.diff().dropna().dt.total_seconds()
    dt_pos = dt[dt > 0]

    dt_median_s = float(dt_pos.median()) if not dt_pos.empty else 0.0
    dt_mean_s = float(dt_pos.mean()) if not dt_pos.empty else 0.0
    fs_hz = (1.0 / dt_median_s) if dt_median_s > 0 else 0.0
    fs_mean_hz = (1.0 / dt_mean_s) if dt_mean_s > 0 else 0.0

    df_sorted = df.sort_values("TIME", kind="mergesort")
    energy_kwh_delta = None
    if "Energy(kWh) ALL" in df_sorted.columns:
        s_kwh = df_sorted["Energy(kWh) ALL"].dropna()
        if len(s_kwh) >= 2:
            energy_kwh_delta = float(s_kwh.iloc[-1] - s_kwh.iloc[0])

    energy_kvah_delta = None
    if "Energy(kVAh) ALL" in df_sorted.columns:
        s_kvah = df_sorted["Energy(kVAh) ALL"].dropna()
        if len(s_kvah) >= 2:
            energy_kvah_delta = float(s_kvah.iloc[-1] - s_kvah.iloc[0])

    tpf_mean = (
        float(df_sorted["TPF ALL AVG"].mean())
        if "TPF ALL AVG" in df_sorted.columns and df_sorted["TPF ALL AVG"].notna().any()
        else None
    )

    return {
        "start_date": t_sorted.iloc[0].to_pydatetime(),
        "end_date": t_sorted.iloc[-1].to_pydatetime(),
        "size": int(len(df_sorted)),
        "dt_median_s": dt_median_s,
        "dt_mean_s": dt_mean_s,
        "fs_hz": fs_hz,
        "fs_mean_hz": fs_mean_hz,
        "energy_kwh_delta": energy_kwh_delta,
        "energy_kvah_delta": energy_kvah_delta,
        "tpf_mean": tpf_mean,
        "v_nom_suggested": suggest_nominal_voltage(df_sorted),
    }


def process_csv_bytes(raw_bytes: bytes, filename: str) -> dict[str, Any]:
    """Parse, validate, and serialize a single uploaded MAR722 CSV without harmonics."""
    base_result: dict[str, Any] = {
        "name": filename,
        "valid": False,
        "errors": [],
        "warnings": [],
        "data_bytes": None,
        "start_date": None,
        "end_date": None,
        "size": 0,
        "dt_median_s": 0.0,
        "dt_mean_s": 0.0,
        "fs_hz": 0.0,
        "fs_mean_hz": 0.0,
        "energy_kwh_delta": None,
        "energy_kvah_delta": None,
        "tpf_mean": None,
        "v_nom_suggested": 220,
    }

    try:
        df = read_csv_filtered(raw_bytes)
        is_valid, errors, warnings = validate_csv(df, filename)
        base_result["valid"] = is_valid
        base_result["errors"] = errors
        base_result["warnings"] = warnings

        if not is_valid:
            base_result["size"] = int(len(df))
            return base_result

        time_col = find_time_column(df.columns)
        if time_col and time_col != "TIME":
            df = df.rename(columns={time_col: "TIME"})

        df["TIME"] = pd.to_datetime(df["TIME"], errors="coerce")
        df = df.dropna(subset=["TIME"]).sort_values("TIME", kind="mergesort").reset_index(drop=True)

        metrics = compute_file_metrics(df)
        base_result.update(metrics)

        buf = io.BytesIO()
        df.to_parquet(buf, index=False)
        base_result["data_bytes"] = buf.getvalue()
        return base_result
    except Exception as exc:  # pragma: no cover - defensive fallback
        base_result["errors"] = [f"Erro ao ler arquivo: {exc}"]
        return base_result


def combine_files_data(
    files_data: dict[str, dict[str, Any]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Concatenate all valid files without resampling or losing rows across sampling rates.

    Returns:
        combined_df: Chronologically sorted DataFrame containing every sample and
            metadata columns ``source_file`` and ``file_order``.
        files_summary_df: Per-file metadata table sorted chronologically.
    """
    valid_entries = [
        info for info in files_data.values() if info.get("valid") and info.get("data_bytes")
    ]
    if not valid_entries:
        return pd.DataFrame(), pd.DataFrame()

    valid_entries.sort(
        key=lambda info: (
            pd.Timestamp(info["start_date"]) if info.get("start_date") else pd.Timestamp.max,
            str(info.get("name", "")),
        )
    )

    frames: list[pd.DataFrame] = []
    summary_rows: list[dict[str, Any]] = []

    for order_idx, info in enumerate(valid_entries, start=1):
        df = pd.read_parquet(io.BytesIO(info["data_bytes"]))
        if "TIME" not in df.columns:
            time_col = find_time_column(df.columns)
            if time_col:
                df = df.rename(columns={time_col: "TIME"})

        df["TIME"] = pd.to_datetime(df["TIME"])
        df["source_file"] = info["name"]
        df["file_order"] = order_idx
        frames.append(df)

        # Backfill metrics if an older session entry lacked sampling metadata
        if "fs_hz" not in info or info.get("fs_hz", 0.0) == 0.0:
            computed = compute_file_metrics(df)
        else:
            computed = info

        summary_rows.append(
            {
                "file_order": order_idx,
                "name": info["name"],
                "start_date": computed["start_date"],
                "end_date": computed["end_date"],
                "size": int(computed["size"]),
                "dt_median_s": float(computed["dt_median_s"]),
                "dt_mean_s": float(computed["dt_mean_s"]),
                "fs_hz": float(computed["fs_hz"]),
                "fs_mean_hz": float(computed["fs_mean_hz"]),
                "energy_kwh_delta": computed.get("energy_kwh_delta"),
                "energy_kvah_delta": computed.get("energy_kvah_delta"),
                "tpf_mean": computed.get("tpf_mean"),
                "v_nom_suggested": computed.get("v_nom_suggested", 220),
            }
        )

    combined_df = pd.concat(frames, ignore_index=True)
    combined_df["TIME"] = pd.to_datetime(combined_df["TIME"])
    combined_df = combined_df.sort_values(["TIME", "file_order"], kind="mergesort").reset_index(
        drop=True
    )

    files_summary_df = pd.DataFrame(summary_rows)
    return combined_df, files_summary_df


def combine_folder_csvs(
    folder: Path,
    progress_callback: Any = None,
) -> tuple[pd.DataFrame, pd.DataFrame, list[dict[str, Any]]]:
    """Load and combine ALL valid MAR722 CSV files from a local folder without data loss.

    Designed for the offline executable: streams each CSV directly from disk ignoring
    harmonic columns and keeps DataFrames in memory without requiring PyArrow/Parquet.
    """
    csv_files = sorted(folder.glob("*.csv"), key=lambda p: p.name.lower())
    if not csv_files:
        return pd.DataFrame(), pd.DataFrame(), []

    loaded: list[tuple[dict[str, Any], pd.DataFrame]] = []
    skipped: list[dict[str, Any]] = []

    for idx, csv_path in enumerate(csv_files, start=1):
        if progress_callback is not None:
            progress_callback(idx, len(csv_files), csv_path.name)
        try:
            df = read_csv_path_filtered(csv_path)
            is_valid, errors, warnings = validate_csv(df, csv_path.name)
            if not is_valid:
                skipped.append({"name": csv_path.name, "errors": errors, "warnings": warnings})
                continue

            time_col = find_time_column(df.columns)
            if time_col and time_col != "TIME":
                df = df.rename(columns={time_col: "TIME"})

            df["TIME"] = pd.to_datetime(df["TIME"], errors="coerce")
            df = (
                df.dropna(subset=["TIME"])
                .sort_values("TIME", kind="mergesort")
                .reset_index(drop=True)
            )
            metrics = compute_file_metrics(df)
            metrics["name"] = csv_path.name
            metrics["warnings"] = warnings
            loaded.append((metrics, df))
        except Exception as exc:
            skipped.append({"name": csv_path.name, "errors": [str(exc)], "warnings": []})

    if not loaded:
        return pd.DataFrame(), pd.DataFrame(), skipped

    loaded.sort(
        key=lambda item: (
            pd.Timestamp(item[0]["start_date"]),
            str(item[0]["name"]),
        )
    )

    frames: list[pd.DataFrame] = []
    summary_rows: list[dict[str, Any]] = []
    for order_idx, (meta, df) in enumerate(loaded, start=1):
        df["source_file"] = meta["name"]
        df["file_order"] = order_idx
        frames.append(df)
        summary_rows.append(
            {
                "file_order": order_idx,
                "name": meta["name"],
                "start_date": meta["start_date"],
                "end_date": meta["end_date"],
                "size": int(meta["size"]),
                "dt_median_s": float(meta["dt_median_s"]),
                "dt_mean_s": float(meta["dt_mean_s"]),
                "fs_hz": float(meta["fs_hz"]),
                "fs_mean_hz": float(meta["fs_mean_hz"]),
                "energy_kwh_delta": meta.get("energy_kwh_delta"),
                "energy_kvah_delta": meta.get("energy_kvah_delta"),
                "tpf_mean": meta.get("tpf_mean"),
                "v_nom_suggested": meta.get("v_nom_suggested", 220),
            }
        )

    combined_df = pd.concat(frames, ignore_index=True)
    combined_df["TIME"] = pd.to_datetime(combined_df["TIME"])
    combined_df = combined_df.sort_values(["TIME", "file_order"], kind="mergesort").reset_index(
        drop=True
    )
    return combined_df, pd.DataFrame(summary_rows), skipped


def extract_file_segments(combined_df: pd.DataFrame) -> list[dict[str, Any]]:
    """Identify contiguous source-file segments in the sorted combined timeline."""
    if combined_df.empty or "source_file" not in combined_df.columns:
        return []

    file_changed = combined_df["source_file"].ne(combined_df["source_file"].shift())
    segment_ids = file_changed.cumsum()

    segments: list[dict[str, Any]] = []
    for _, grp in combined_df.groupby(segment_ids, sort=False):
        t = grp["TIME"]
        dt = t.diff().dropna().dt.total_seconds()
        dt_pos = dt[dt > 0]
        dt_med = float(dt_pos.median()) if not dt_pos.empty else 0.0
        fs_hz = (1.0 / dt_med) if dt_med > 0 else 0.0
        segments.append(
            {
                "name": str(grp["source_file"].iloc[0]),
                "file_order": int(grp["file_order"].iloc[0])
                if "file_order" in grp.columns
                else len(segments) + 1,
                "start_time": t.iloc[0],
                "end_time": t.iloc[-1],
                "size": int(len(grp)),
                "dt_median_s": dt_med,
                "fs_hz": fs_hz,
            }
        )
    return segments
