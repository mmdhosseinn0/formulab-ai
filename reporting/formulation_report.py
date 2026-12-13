"""Traceable exports of a single saved formulation revision."""

from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Font
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from core.formulation import Formulation, calculate
from database.repository import Revision


def excel_report(formula: Formulation, revision: Revision) -> bytes:
    result = calculate(formula)
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    for row in [("FormuLab AI", "Formulation report"), ("Formulation", formula.name), ("Revision", revision.revision),
                ("Revision ID", revision.id), ("Saved UTC", revision.saved_at),
                ("Generated UTC", datetime.now(timezone.utc).isoformat()),
                ("Batch mass (kg)", formula.batch_kg), ("Total mass (kg)", result.total_kg),
                ("Protein (%)", result.protein_pct), ("Fat (%)", result.fat_pct),
                ("Solids (%)", result.solids_pct), ("Moisture (%)", result.moisture_pct),
                ("Ingredient cost (CU)", result.cost), ("Cost (CU/kg)", result.cost_per_kg),
                ("Data label", "DEMO DATA" if result.demo else "USER DATA - unverified"),
                ("Limitations", "As-mixed estimates. No safety, regulatory or model validation."),
                ("Experiment ID", "Not linked"), ("ML and optimization results", "Not included")]:
        summary.append(row)
    sheet = wb.create_sheet("Ingredients")
    sheet.append(["ID", "Ingredient", "Inclusion %", "Mass kg", "Protein %", "Fat %", "Solids %", "Price CU/kg", "Cost CU", "Min %", "Max %", "Lock %", "Constraint source", "Data source", "Label"])
    for row in result.contributions:
        item, ingredient = row.item, row.item.ingredient
        sheet.append([ingredient.ingredient_id, ingredient.name, item.inclusion_pct, row.mass_kg,
                      ingredient.protein_pct, ingredient.fat_pct, ingredient.effective_solids_pct,
                      ingredient.price_per_kg, row.cost, item.minimum, item.maximum, item.lock_pct,
                      item.source, ingredient.source, ingredient.data_label])
    targets = wb.create_sheet("Targets")
    targets.append(["Metric", "Minimum %", "Maximum %", "Actual %", "Within range", "Source"])
    for entry in result.targets:
        targets.append([entry.target.metric, entry.target.minimum, entry.target.maximum,
                        entry.actual_pct, entry.within_range, entry.target.source])
    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for row in ws:
            for cell in row:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
        ws.column_dimensions["A"].width = 26
        ws.column_dimensions["B"].width = 42
    output = BytesIO()
    wb.save(output)
    wb.close()
    return output.getvalue()


def pdf_report(formula: Formulation, revision: Revision, *, experiment_sections: list[tuple[str, str]] | None = None) -> bytes:
    result = calculate(formula)
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=(210 * mm, 297 * mm), leftMargin=18 * mm, rightMargin=18 * mm)
    styles = getSampleStyleSheet()
    def paragraph(value: object, style="BodyText"):
        return Paragraph(escape(str(value)).replace("\n", "<br/>"), styles[style])
    flow = [paragraph("FormuLab AI — Formulation report", "Title"),
            paragraph(f"{formula.name} | revision {revision.revision} | {revision.id}"),
            paragraph(f"Saved: {revision.saved_at} | Generated: {datetime.now(timezone.utc).isoformat()}"),
            paragraph("DEMO DATA — illustrative only" if result.demo else "USER DATA — not independently verified"),
            Spacer(1, 8), paragraph("Mass balance and composition", "Heading2"),
            paragraph(f"Batch {formula.batch_kg:.4f} kg; calculated total {result.total_kg:.4f} kg; difference {result.closure_kg:+.6g} kg."),
            paragraph(f"Protein {result.protein_pct:.4f}%; fat {result.fat_pct:.4f}%; solids {result.solids_pct:.4f}%; moisture {result.moisture_pct:.4f}% (wet basis)."),
            paragraph(f"Ingredient cost {result.cost:.2f} CU; {result.cost_per_kg:.4f} CU/kg. Other production costs excluded."),
            Spacer(1, 8), paragraph("Ingredient composition", "Heading2")]
    table = [[paragraph(x) for x in ("Material", "Inclusion %", "Mass kg", "Cost CU")]]
    for row in result.contributions:
        table.append([paragraph(row.item.ingredient.name), paragraph(f"{row.item.inclusion_pct:.4f}"),
                      paragraph(f"{row.mass_kg:.4f}"), paragraph(f"{row.cost:.2f}")])
    t = Table(table, colWidths=[76*mm, 30*mm, 30*mm, 30*mm], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5edfa")),
                           ("GRID", (0, 0), (-1, -1), .3, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    flow.extend([t, Spacer(1, 8), paragraph("Targets and references", "Heading2")])
    for entry in result.targets:
        flow.append(paragraph(f"{entry.target.metric}: {entry.actual_pct:.4f}% (range {entry.target.minimum:g}–{entry.target.maximum:g}%); source: {entry.target.source}"))
    if not result.targets:
        flow.append(paragraph("No targets recorded."))
    flow.append(paragraph("Ingredient sources and constraints", "Heading2"))
    for item in formula.items:
        flow.append(paragraph(f"{item.ingredient.name} [{item.ingredient.data_label}]: {item.ingredient.source}; bounds {item.minimum:g}–{item.maximum:g}%; lock {item.lock_pct if item.lock_pct is not None else 'none'}; constraint source: {item.source}"))
    flow.extend([paragraph("Assumptions and limitations", "Heading2"),
                 paragraph("Wet-basis, as-mixed calculation; no processing losses. Values depend on entered specifications. No model or optimization run is linked to this report. Verify safety, allergens, shelf life, labeling and regulations independently.")])
    if experiment_sections:
        flow.extend(paragraph(value, style) for value, style in experiment_sections)
    else:
        flow.append(paragraph("No experiment linked to this report."))
    doc.build(flow)
    return output.getvalue()
