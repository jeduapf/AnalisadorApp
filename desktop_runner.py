"""Standalone offline executable entrypoint for processing unlimited MAR722 CSV folders."""

from __future__ import annotations

import argparse
import sys
import time
import webbrowser
from pathlib import Path

from utils.data_loader import combine_folder_csvs
from utils.report_html import build_full_html_report


def _pick_folder_gui() -> Path | None:
    """Open a native Windows folder selection dialog via tkinter."""
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    chosen = filedialog.askdirectory(title="Selecione a pasta com os arquivos CSV do MAR722")
    root.destroy()
    return Path(chosen) if chosen else None


def _ask_vnom_gui(suggested: float) -> float:
    """Ask nominal voltage via tkinter dialog, falling back to suggested voltage."""
    import tkinter as tk
    from tkinter import simpledialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    val = simpledialog.askfloat(
        "Tensão Nominal",
        "Informe a tensão nominal (V) para as faixas de conformidade (±5%):",
        initialvalue=suggested,
        minvalue=10.0,
        maxvalue=50000.0,
    )
    root.destroy()
    return float(val) if val is not None else suggested


def run_folder_report(
    folder: Path,
    output_path: Path | None = None,
    v_nom: float | None = None,
    target_pf: float = 0.92,
    offline_js: bool = False,
    open_browser: bool = True,
) -> Path:
    """Process all CSVs in *folder* and write a single unified HTML report."""
    t0 = time.perf_counter()
    print(f"\n[Analisador MAR722 Offline] Pasta selecionada: {folder}")

    def _on_progress(idx: int, total: int, name: str) -> None:
        print(f"  [{idx}/{total}] Lendo {name} (ignorando harmônicos)...", flush=True)

    combined_df, summary_df, skipped = combine_folder_csvs(folder, progress_callback=_on_progress)

    if skipped:
        print(f"\n[Aviso] {len(skipped)} arquivo(s) ignorado(s) por erro/formato:")
        for item in skipped:
            print(f"  - {item['name']}: {', '.join(item['errors'])}")

    if combined_df.empty:
        raise RuntimeError(f"Nenhum arquivo CSV válido do MAR722 foi encontrado em: {folder}")

    suggested_v = (
        float(summary_df["v_nom_suggested"].mode().iloc[0])
        if "v_nom_suggested" in summary_df.columns and not summary_df.empty
        else 220.0
    )
    final_vnom = v_nom if v_nom is not None else suggested_v

    print(
        f"\n[Resumo] {len(summary_df)} arquivo(s) válido(s), "
        f"{len(combined_df):,} registros totais combinados sem perda de dados."
    )
    print("[Gerando HTML] Construindo gráficos plotly_white e tabelas...")

    html_content = build_full_html_report(
        combined_df,
        summary_df,
        v_nom=final_vnom,
        target_pf=target_pf,
        show_band=True,
        show_warning_band=True,
        compress_gaps=True,
        max_points_per_segment=800,
        include_plotlyjs=True if offline_js else "cdn",
    )

    out_file = output_path or (folder / "relatorio_mar722_completo.html")
    out_file.write_text(html_content, encoding="utf-8")
    size_mb = out_file.stat().st_size / (1024 * 1024)
    elapsed = time.perf_counter() - t0
    print(f"[Concluído] Relatório salvo em: {out_file} ({size_mb:.2f} MB) em {elapsed:.1f}s")

    if open_browser:
        webbrowser.open(out_file.resolve().as_uri())

    return out_file


def main(argv: list[str] | None = None) -> int:
    """CLI / GUI entrypoint for AnalisadorMAR722.exe."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Gera relatório HTML único a partir de todos os CSVs MAR722 de uma pasta."
    )
    parser.add_argument("--folder", type=Path, default=None, help="Pasta contendo os CSVs.")
    parser.add_argument("--output", type=Path, default=None, help="Arquivo HTML de saída.")
    parser.add_argument("--vnom", type=float, default=None, help="Tensão nominal (V).")
    parser.add_argument("--pf", type=float, default=0.92, help="Fator de potência de referência.")
    parser.add_argument(
        "--offline-js",
        action="store_true",
        help="Embute plotly.js no HTML para abrir totalmente sem internet (+4.5 MB).",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Não abrir o navegador automaticamente após gerar o HTML.",
    )
    args = parser.parse_args(argv)

    interactive = args.folder is None
    folder = args.folder
    if folder is None:
        try:
            folder = _pick_folder_gui()
        except Exception:
            raw = input("Digite o caminho da pasta com os arquivos CSV: ").strip().strip('"')
            folder = Path(raw) if raw else None

    if folder is None or not folder.exists():
        print("Nenhuma pasta válida selecionada. Encerrando.")
        return 1

    v_nom = args.vnom
    if interactive and v_nom is None:
        try:
            v_nom = _ask_vnom_gui(220.0)
        except Exception:
            v_nom = None

    try:
        run_folder_report(
            folder=folder,
            output_path=args.output,
            v_nom=v_nom,
            target_pf=args.pf,
            offline_js=args.offline_js,
            open_browser=not args.no_open,
        )
    except Exception as exc:
        print(f"\n[Erro] {exc}")
        if interactive:
            input("\nPressione ENTER para fechar...")
        return 1

    if interactive:
        input("\nPressione ENTER para fechar...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
