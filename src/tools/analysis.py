"""Universal file reader and quantitative/qualitative data analysis tools."""

import json
from typing import List, Optional

import numpy as np
import pandas as pd
from docx import Document
from langchain_core.tools import tool
from pptx import Presentation
from pypdf import PdfReader

from src.config import PROJECT_ROOT
from src.security import resolve_workspace_path

MAX_FILE_BYTES = 10 * 1024 * 1024


@tool
def list_files(directory: str = "knowledge") -> str:
    """List files in a project or user directory ('knowledge' or 'data') to discover analyzable files."""
    try:
        target = resolve_workspace_path(directory)
    except PermissionError as exc:
        return str(exc)
    if not target.is_dir():
        return f"Directory not found: {directory}"

    entries = []
    for item in sorted(target.rglob("*")):
        if any(part.startswith(".") or part == "__pycache__" for part in item.parts):
            continue
        if item.is_file():
            rel = item.relative_to(PROJECT_ROOT)
            size_kb = item.stat().st_size / 1024.0
            entries.append(f"- {rel} ({size_kb:.1f} KB)")

    if not entries:
        return f"No files found in '{directory}'."
    return f"Files in '{directory}':\n" + "\n".join(entries[:100])


@tool
def read_document_file(file_path: str, max_chars: int = 12000) -> str:
    """Read and extract content from .txt, .md, .pdf, .pptx, .docx, .csv, .xlsx, or .json files."""
    if isinstance(max_chars, bool) or max_chars < 1 or max_chars > 50_000:
        return "Error: max_chars must be between 1 and 50000."
    try:
        path = resolve_workspace_path(file_path)
    except PermissionError as exc:
        return str(exc)
    if not path.is_file():
        return f"File not found: {file_path}"
    if path.stat().st_size > MAX_FILE_BYTES:
        return "File is too large to read (limit 10 MB)."

    ext = path.suffix.lower()
    try:
        if ext in {".txt", ".md", ".log", ".py", ".yaml", ".yml"}:
            text = path.read_text(encoding="utf-8", errors="replace")
            return _truncate(f"File: {path.name}\n\n{text}", max_chars)

        if ext == ".json":
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
            pretty = json.dumps(data, indent=2, ensure_ascii=False)
            return _truncate(f"JSON File: {path.name}\n\n{pretty}", max_chars)

        if ext == ".pdf":
            reader = PdfReader(str(path))
            if reader.is_encrypted:
                return "Error: encrypted PDF files are not supported."
            pages = []
            for idx, page in enumerate(reader.pages, start=1):
                page_text = (page.extract_text() or "").strip()
                pages.append(f"--- Page {idx} ---\n{page_text}")
            return _truncate(f"PDF File: {path.name} ({len(reader.pages)} pages)\n\n" + "\n\n".join(pages), max_chars)

        if ext == ".pptx":
            prs = Presentation(str(path))
            slides_text = []
            for idx, slide in enumerate(prs.slides, start=1):
                parts = []
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        txt = "\n".join(p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip())
                        if txt:
                            parts.append(txt)
                    if shape.has_table:
                        rows = []
                        for row in shape.table.rows:
                            rows.append(" | ".join(cell.text.strip() for cell in row.cells))
                        parts.append("[Table]\n" + "\n".join(rows))
                if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                    notes = slide.notes_slide.notes_text_frame.text.strip()
                    if notes:
                        parts.append(f"[Speaker Notes]: {notes}")
                slides_text.append(f"--- Slide {idx} ---\n" + "\n".join(parts))
            return _truncate(
                f"PowerPoint File: {path.name} ({len(prs.slides)} slides)\n\n" + "\n\n".join(slides_text),
                max_chars,
            )

        if ext == ".docx":
            doc = Document(str(path))
            blocks = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            for t_idx, table in enumerate(doc.tables, start=1):
                rows = [" | ".join(c.text.strip() for c in r.cells) for r in table.rows]
                blocks.append(f"[Table {t_idx}]\n" + "\n".join(rows))
            return _truncate(f"Word File: {path.name}\n\n" + "\n\n".join(blocks), max_chars)

        if ext in {".csv", ".xlsx", ".xls"}:
            if ext == ".csv":
                df = pd.read_csv(path)
                sheet_info = ""
            else:
                xl = pd.ExcelFile(path)
                df = xl.parse(xl.sheet_names[0])
                sheet_info = f"Sheets: {xl.sheet_names} (showing '{xl.sheet_names[0]}')\n"

            summary = [
                f"Tabular File: {path.name} | Shape: {df.shape[0]} rows x {df.shape[1]} cols",
                sheet_info.strip(),
                f"Columns & Types:\n{df.dtypes.to_string()}",
                f"Missing Values:\n{df.isna().sum().to_string()}",
                f"Numeric Summary:\n{df.describe(include=[np.number]).to_string()}",
                f"First 15 Rows:\n{df.head(15).to_string(index=False)}",
            ]
            return _truncate("\n\n".join(s for s in summary if s), max_chars)

        return f"Unsupported file format '{ext}'. Supported: .txt, .md, .pdf, .pptx, .docx, .csv, .xlsx, .xls, .json"
    except Exception as exc:
        return f"Error reading '{file_path}': {exc}"


@tool
def analyze_tabular_data(
    file_path: str,
    group_by_column: str = "",
    value_column: str = "",
    sheet_name: str = "",
) -> str:
    """Perform aggregations, group-by breakdowns, and correlations on a CSV or Excel file."""
    try:
        path = resolve_workspace_path(file_path)
    except PermissionError as exc:
        return str(exc)
    if not path.is_file():
        return f"File not found: {file_path}"
    if path.stat().st_size > MAX_FILE_BYTES:
        return "File is too large to read (limit 10 MB)."

    try:
        if path.suffix.lower() == ".csv":
            df = pd.read_csv(path)
        elif path.suffix.lower() in {".xlsx", ".xls"}:
            df = pd.read_excel(path, sheet_name=sheet_name or 0)
        else:
            return "Error: analyze_tabular_data supports .csv, .xlsx, and .xls files."

        lines = [f"Dataset '{path.name}': {df.shape[0]} rows, {df.shape[1]} columns ({list(df.columns)})"]

        if group_by_column and value_column:
            if group_by_column not in df.columns or value_column not in df.columns:
                return f"Column not found. Available columns: {list(df.columns)}"
            grouped = (
                df.groupby(group_by_column)[value_column]
                .agg(["count", "sum", "mean", "min", "max"])
                .sort_values("sum", ascending=False)
            )
            lines.append(f"\nGrouped '{value_column}' by '{group_by_column}':\n{grouped.to_string()}")

        numeric_df = df.select_dtypes(include=[np.number])
        if not numeric_df.empty and numeric_df.shape[1] >= 2:
            lines.append(f"\nCorrelation Matrix:\n{numeric_df.corr().round(3).to_string()}")

        return _truncate("\n".join(lines), 10000)
    except Exception as exc:
        return f"Tabular analysis error: {exc}"


@tool
def analyze_numeric_series(values: List[float], labels: Optional[List[str]] = None) -> str:
    """Compute descriptive statistics, period-over-period growth, trend direction, and anomalies for a number list."""
    if not values:
        return "Error: values list is empty."
    if labels is not None and len(labels) != len(values):
        return "Error: labels must have the same length as values."

    arr = np.array(values, dtype=float)
    if not np.isfinite(arr).all():
        return "Error: values must all be finite numbers."
    q1, median, q3 = np.percentile(arr, [25, 50, 75])
    iqr = q3 - q1
    lower_bound = q1 - 1.5 * iqr
    upper_bound = q3 + 1.5 * iqr
    outliers = [
        (labels[i] if labels and i < len(labels) else f"index {i}", float(v))
        for i, v in enumerate(arr)
        if v < lower_bound or v > upper_bound
    ]

    lines = [
        f"Numeric Series Analysis (n={len(arr)}):",
        f"- Sum: {np.sum(arr):,.2f} | Mean: {np.mean(arr):,.2f} | Median: {median:,.2f}",
        f"- Std Dev: {np.std(arr, ddof=1) if len(arr) > 1 else 0.0:,.2f} | Min: {np.min(arr):,.2f} | Max: {np.max(arr):,.2f}",
        f"- Quartiles: Q1={q1:,.2f}, Q3={q3:,.2f}",
    ]

    if len(arr) >= 2:
        changes = []
        for i in range(1, len(arr)):
            prev = arr[i - 1]
            pct = ((arr[i] - prev) / abs(prev) * 100.0) if prev != 0 else 0.0
            lbl = labels[i] if labels and i < len(labels) else f"P{i+1}"
            changes.append(f"{lbl}: {pct:+.1f}%")
        slope = float(np.polyfit(np.arange(len(arr)), arr, 1)[0])
        direction = "upward" if slope > 0 else ("downward" if slope < 0 else "flat")
        lines.append(f"- Overall Trend: {direction} (slope {slope:+,.2f}/period)")
        lines.append(f"- Period-over-Period Changes: {', '.join(changes)}")

    lines.append(f"- Outliers Detected (IQR): {outliers if outliers else 'None'}")
    return "\n".join(lines)


def _truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n\n...[truncated due to length]"


tools = [list_files, read_document_file, analyze_tabular_data, analyze_numeric_series]
