"""Excel-compatible export helpers."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def write_workbook(datasets: dict[str, pd.DataFrame], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for filename, df in datasets.items():
            sheet_name = filename.removesuffix(".csv")[:31]
            df.to_excel(writer, sheet_name=sheet_name, index=False)
