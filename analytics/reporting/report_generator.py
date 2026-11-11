from datetime import datetime, timezone
from io import BytesIO
from typing import Any

from fpdf import FPDF
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import text
from sqlalchemy.orm import Session


def fetch_executive_report_payload(db: Session) -> dict[str, Any]:
    """Consulta las vistas curadas para alimentar reportes PDF y Excel."""
    summary_row = db.execute(text("SELECT * FROM curated.v_executive_summary LIMIT 1")).mappings().first()
    project_rows = db.execute(
        text("SELECT * FROM curated.v_project_dashboard ORDER BY project_key ASC")
    ).mappings().all()
    risk_rows = db.execute(
        text("SELECT * FROM curated.v_risk_dashboard ORDER BY risk_score DESC LIMIT 20")
    ).mappings().all()

    return {
        "summary": dict(summary_row) if summary_row else {},
        "projects": [dict(r) for r in project_rows],
        "risks": [dict(r) for r in risk_rows],
    }


def _style_header_row(ws, row_idx: int = 1) -> None:
    fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    font = Font(color="FFFFFF", bold=True)
    for cell in ws[row_idx]:
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center")


def _auto_fit_columns(ws) -> None:
    for column_cells in ws.columns:
        max_len = max((len(str(c.value or "")) for c in column_cells), default=10)
        col_letter = column_cells[0].column_letter
        ws.column_dimensions[col_letter].width = min(max_len + 4, 42)


def export_executive_excel(
    summary: dict[str, Any],
    projects: list[dict[str, Any]],
    risks: list[dict[str, Any]],
) -> bytes:
    """Genera un libro Excel (.xlsx) multi-hoja del portafolio ejecutivo."""
    wb = openpyxl.Workbook()

    ws_exec = wb.active
    ws_exec.title = "Executive Summary"
    ws_exec.append(["Metric", "Value"])
    _style_header_row(ws_exec)
    for key, val in summary.items():
        ws_exec.append([str(key), float(val) if hasattr(val, "quantize") else str(val)])
    _auto_fit_columns(ws_exec)

    ws_proj = wb.create_sheet("Project Portfolio")
    proj_cols = [
        "project_id",
        "project_name",
        "project_type",
        "status",
        "budget",
        "total_planned_cost",
        "total_actual_cost",
        "total_cost_variance",
        "avg_spi",
        "latest_actual_progress",
        "performance_status",
    ]
    ws_proj.append(proj_cols)
    _style_header_row(ws_proj)
    for row in projects:
        ws_proj.append([
            float(row.get(c)) if hasattr(row.get(c), "quantize") else row.get(c)
            for c in proj_cols
        ])
    _auto_fit_columns(ws_proj)

    ws_risk = wb.create_sheet("Top Risks")
    risk_cols = [
        "risk_id",
        "project_name",
        "risk_name",
        "risk_category",
        "probability",
        "severity_score",
        "impact_cost",
        "impact_days",
        "risk_score",
        "computed_risk_level",
    ]
    ws_risk.append(risk_cols)
    _style_header_row(ws_risk)
    for row in risks:
        ws_risk.append([
            float(row.get(c)) if hasattr(row.get(c), "quantize") else row.get(c)
            for c in risk_cols
        ])
    _auto_fit_columns(ws_risk)

    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def _safe_ascii(value: Any, max_len: int = 28) -> str:
    text_val = str(value if value is not None else "-").encode("latin-1", "replace").decode("latin-1")
    return text_val[: max_len - 2] + ".." if len(text_val) > max_len else text_val


def export_executive_pdf(
    summary: dict[str, Any],
    projects: list[dict[str, Any]],
    risks: list[dict[str, Any]],
) -> bytes:
    """Genera un reporte PDF ejecutivo (Entregable D17)."""
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()

    # Header
    pdf.set_fill_color(31, 78, 120)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 12, "Prometheus Analytics Platform - Executive Portfolio Report", new_x="LMARGIN", new_y="NEXT", fill=True)

    pdf.set_text_color(80, 80, 80)
    pdf.set_font("Helvetica", "", 9)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pdf.cell(0, 7, f"Generated: {generated_at}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # KPI Summary
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "1. Executive KPI Snapshot", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    kpis = [
        f"Projects: {summary.get('active_projects', 0)}/{summary.get('total_projects', 0)}",
        f"Total Budget: ${float(summary.get('total_budget', 0)):,.0f}",
        f"Actual Cost: ${float(summary.get('total_actual_cost', 0)):,.0f}",
        f"Avg SPI: {float(summary.get('avg_spi', 1.0)):.2f}",
        f"Workforce Hours: {float(summary.get('total_hours_worked', 0)):,.0f}h",
    ]
    pdf.cell(0, 7, "  |  ".join(kpis), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Project Table
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "2. Project Portfolio Performance", new_x="LMARGIN", new_y="NEXT")
    headers = [("ID", 28), ("Project Name", 78), ("Type", 38), ("Budget ($)", 36), ("Actual ($)", 36), ("SPI", 20), ("Status", 32)]
    pdf.set_fill_color(226, 232, 240)
    pdf.set_font("Helvetica", "B", 9)
    for title, width in headers:
        pdf.cell(width, 7, title, border=1, fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 9)
    for row in projects[:15]:
        pdf.cell(28, 6, _safe_ascii(row.get("project_id"), 14), border=1)
        pdf.cell(78, 6, _safe_ascii(row.get("project_name"), 38), border=1)
        pdf.cell(38, 6, _safe_ascii(row.get("project_type"), 18), border=1)
        pdf.cell(36, 6, f"{float(row.get('budget', 0)):,.0f}", border=1, align="R")
        pdf.cell(36, 6, f"{float(row.get('total_actual_cost', 0)):,.0f}", border=1, align="R")
        pdf.cell(20, 6, f"{float(row.get('avg_spi', 1.0)):.2f}", border=1, align="R")
        pdf.cell(32, 6, _safe_ascii(row.get("performance_status"), 15), border=1)
        pdf.ln()

    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "3. Top Portfolio Risks", new_x="LMARGIN", new_y="NEXT")
    r_headers = [("Risk ID", 26), ("Project", 62), ("Risk", 72), ("Category", 34), ("Impact ($)", 34), ("Score", 20), ("Level", 20)]
    pdf.set_font("Helvetica", "B", 9)
    for title, width in r_headers:
        pdf.cell(width, 7, title, border=1, fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 9)
    for row in risks[:10]:
        pdf.cell(26, 6, _safe_ascii(row.get("risk_id"), 12), border=1)
        pdf.cell(62, 6, _safe_ascii(row.get("project_name"), 28), border=1)
        pdf.cell(72, 6, _safe_ascii(row.get("risk_name"), 34), border=1)
        pdf.cell(34, 6, _safe_ascii(row.get("risk_category"), 16), border=1)
        pdf.cell(34, 6, f"{float(row.get('impact_cost', 0)):,.0f}", border=1, align="R")
        pdf.cell(20, 6, f"{float(row.get('risk_score', 0)):.1f}", border=1, align="R")
        pdf.cell(20, 6, _safe_ascii(row.get("computed_risk_level"), 10), border=1)
        pdf.ln()

    return bytes(pdf.output())

