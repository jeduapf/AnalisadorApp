"""Streamlit UI helpers and cached wrappers for AnalisadorApp."""

from __future__ import annotations

import base64
from html import escape
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from utils.data_loader import combine_files_data, process_csv_bytes, validate_csv

ASSETS_DIR = Path(__file__).resolve().parent / "assets"


def load_base_css() -> None:
    """Load external responsive CSS from assets/base.css into the Streamlit page."""
    css_path = ASSETS_DIR / "base.css"
    if css_path.exists():
        css = css_path.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def _cached_process_csv_bytes(raw_bytes: bytes, filename: str) -> dict[str, Any]:
    return process_csv_bytes(raw_bytes, filename)


def process_uploaded_file(uploaded_file: Any) -> dict[str, Any]:
    """Read an uploaded Streamlit file and process it without harmonic columns."""
    raw_bytes = uploaded_file.getvalue()
    return _cached_process_csv_bytes(raw_bytes, uploaded_file.name)


@st.cache_data(show_spinner=False)
def load_combined_data(
    files_data: dict[str, dict[str, Any]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Combine valid uploaded files chronologically without resampling or data loss."""
    return combine_files_data(files_data)


def render_file_pills(files_summary_df: pd.DataFrame) -> None:
    """Render compact per-file badges showing filename and sampling frequency."""
    if files_summary_df.empty:
        return
    pills_html: list[str] = ['<div class="file-pill-row">']
    for _, row in files_summary_df.iterrows():
        name = escape(str(row["name"]))
        fs_hz = float(row.get("fs_hz", 0.0) or 0.0)
        dt_s = float(row.get("dt_median_s", 0.0) or 0.0)
        size = int(row.get("size", 0))
        fs_label = f"{fs_hz:.3g} Hz ({dt_s:.3g}s)" if fs_hz > 0 else "n/d"
        pills_html.append(
            f'<span class="file-pill">'
            f"<span>📄 {name}</span>"
            f'<span class="file-pill-fs">{fs_label}</span>'
            f"<span>· {size:,} reg.</span>"
            f"</span>"
        )
    pills_html.append("</div>")
    st.markdown("".join(pills_html), unsafe_allow_html=True)


def render_kpi_cards(cards: list[dict[str, str]]) -> None:
    """Render a mobile-responsive CSS grid of KPI summary cards."""
    if not cards:
        return
    html_parts: list[str] = ['<div class="kpi-grid">']
    for card in cards:
        label = escape(card.get("label", ""))
        value = escape(card.get("value", ""))
        sub = escape(card.get("sub", ""))
        sub_html = f'<div class="kpi-sub">{sub}</div>' if sub else ""
        html_parts.append(
            f'<div class="kpi-card">'
            f'<div class="kpi-label">{label}</div>'
            f'<div class="kpi-value">{value}</div>'
            f"{sub_html}"
            f"</div>"
        )
    html_parts.append("</div>")
    st.markdown("".join(html_parts), unsafe_allow_html=True)


def footnote(img_path: str, name: str, year: str, version: str, link: str) -> None:
    """Render responsive developer footer styled via assets/base.css."""
    path = Path(img_path)
    img_html = ""
    if path.exists():
        b64 = base64.b64encode(path.read_bytes()).decode("ascii")
        img_html = (
            f'<a href="{escape(link)}" target="_blank" rel="noopener noreferrer">'
            f'<img class="footer-avatar" src="data:image/png;base64,{b64}" alt="{escape(name)}">'
            f"</a>"
        )

    st.markdown("---")
    st.markdown(
        f"""
        <div class="footer-container">
            {img_html}
            <div class="footer-text">
                <span>{escape(name)}</span>
                <span>{escape(year)}</span>
                <span>v{escape(version)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


__all__ = [
    "footnote",
    "load_base_css",
    "load_combined_data",
    "process_uploaded_file",
    "render_file_pills",
    "render_kpi_cards",
    "validate_csv",
]
