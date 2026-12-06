"""ReportLab renderer for CompanyIQ executive reports."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable

from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, Rect, String
from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.pdfgen.canvas import Canvas

NAVY = HexColor("#17233D")
BLUE = HexColor("#526DE5")
LIGHT_BLUE = HexColor("#EEF1FF")
SLATE = HexColor("#5F6B7A")
BORDER = HexColor("#DDE3EC")
PALE = HexColor("#F7F9FC")
GREEN = HexColor("#198754")
AMBER = HexColor("#B7791F")
RED = HexColor("#C24156")


class NumberedCanvas(Canvas):
    """Store page states so the footer can include total page count."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        Canvas.__init__(self, *args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(total)
            super().showPage()
        Canvas.save(self)

    def draw_page_number(self, total: int) -> None:
        width, _ = A4
        self.saveState()
        self.setStrokeColor(BORDER)
        self.line(18 * mm, 14 * mm, width - 18 * mm, 14 * mm)
        self.setFont("Helvetica", 7)
        self.setFillColor(SLATE)
        self.drawString(18 * mm, 9 * mm, "CompanyIQ · Executive Business Report")
        self.drawRightString(width - 18 * mm, 9 * mm, f"Page {self._pageNumber} of {total}")
        self.restoreState()

def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    value = "" if text is None else str(text)
    return Paragraph(value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), style)


def _fmt(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return f"{value:,.3f}".rstrip("0").rstrip(".")
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def _table(rows: list[list[Any]], widths: list[float], styles: dict[str, ParagraphStyle], *, header: bool = True) -> Table:
    converted = []
    for row_index, row in enumerate(rows):
        converted.append([_p(cell, styles["table_header" if header and row_index == 0 else "table_cell"]) for cell in row])
    table = Table(converted, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        commands += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    for row_index in range(1 if header else 0, len(rows)):
        if row_index % 2 == (1 if header else 0):
            commands.append(("BACKGROUND", (0, row_index), (-1, row_index), PALE))
    table.setStyle(TableStyle(commands))
    return table


def _section(title: str, styles: dict[str, ParagraphStyle]) -> list[Any]:
    return [Spacer(1, 4 * mm), _p(title, styles["section"]), Spacer(1, 2 * mm)]


def _chart_drawing(title: str, labels: list[str], values: list[float], kind: str = "bar") -> Drawing | None:
    clean = [(str(label)[:16], float(value)) for label, value in zip(labels, values) if isinstance(value, (int, float))]
    if not clean:
        return None
    clean = clean[:12]
    width, height = 165 * mm, 72 * mm
    drawing = Drawing(width, height)
    left, bottom, right, top = 36, 21, width - 10, height - 17
    max_value = max(abs(value) for _, value in clean) or 1
    drawing.add(String(0, height - 8, title[:90], fontName="Helvetica-Bold", fontSize=9, fillColor=NAVY))
    drawing.add(Line(left, bottom, left, top, strokeColor=BORDER))
    drawing.add(Line(left, bottom, right, bottom, strokeColor=BORDER))
    drawing.add(String(2, top - 2, _fmt(max_value), fontSize=6, fillColor=SLATE))
    drawing.add(String(2, bottom - 2, "0", fontSize=6, fillColor=SLATE))
    if kind == "line":
        points = []
        step = (right - left) / max(len(clean) - 1, 1)
        for index, (label, value) in enumerate(clean):
            x = left + index * step
            y = bottom + (value / max_value) * (top - bottom)
            points.append((x, y))
            drawing.add(Circle(x, y, 2.3, fillColor=BLUE, strokeColor=colors.white, strokeWidth=0.7))
            if index in {0, len(clean) - 1}:
                drawing.add(String(x - 12, bottom - 12, label, fontSize=5.5, fillColor=SLATE))
        if len(points) > 1:
            drawing.add(PolyLine(points, strokeColor=BLUE, strokeWidth=2))
    else:
        slot = (right - left) / len(clean)
        for index, (label, value) in enumerate(clean):
            bar_width = slot * 0.58
            x = left + index * slot + (slot - bar_width) / 2
            bar_height = max(1, (value / max_value) * (top - bottom))
            drawing.add(Rect(x, bottom, bar_width, bar_height, fillColor=BLUE, strokeColor=None, rx=2, ry=2))
            drawing.add(String(x, bottom - 12, label, fontSize=5.5, fillColor=SLATE))
    return drawing


def _chart_from_recommendation(chart: Any) -> Drawing | None:
    if chart.chart_type == "line":
        axis = chart.y_axis[0].data_key if chart.y_axis else "value"
        labels = [row.get(chart.x_axis.data_key, "") for row in chart.data]
        values = [row.get(axis) for row in chart.data]
        return _chart_drawing(chart.title, labels, values, "line")
    axis = chart.y_axis[0].data_key if chart.y_axis else "value"
    labels = [row.get(chart.x_axis.data_key, row.get("category", "")) for row in chart.data]
    values = [row.get(axis, row.get("value")) for row in chart.data]
    return _chart_drawing(chart.title, labels, values, "bar")


def build_pdf_report(
    output_path: Any,
    *,
    dataset: Any,
    analysis: Any,
    quality: Any,
    business: Any,
    charts: Any,
    ai: Any,
    analysis_date: date,
) -> None:
    """Build a polished report exclusively from verified service results."""

    styles = getSampleStyleSheet()
    report_styles = {
        "cover_kicker": ParagraphStyle("cover_kicker", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10, textColor=BLUE, tracking=1.4, alignment=TA_CENTER),
        "cover_title": ParagraphStyle("cover_title", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=28, leading=32, textColor=NAVY, alignment=TA_CENTER, spaceAfter=10),
        "cover_subtitle": ParagraphStyle("cover_subtitle", parent=styles["Normal"], fontSize=11, leading=17, textColor=SLATE, alignment=TA_CENTER),
        "section": ParagraphStyle("section", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=NAVY, spaceBefore=7, spaceAfter=4),
        "subsection": ParagraphStyle("subsection", parent=styles["Heading3"], fontName="Helvetica-Bold", fontSize=10, leading=14, textColor=NAVY, spaceBefore=5, spaceAfter=3),
        "body": ParagraphStyle("body", parent=styles["BodyText"], fontName="Helvetica", fontSize=9, leading=14, textColor=SLATE, spaceAfter=5),
        "small": ParagraphStyle("small", parent=styles["BodyText"], fontSize=7.5, leading=10, textColor=SLATE),
        "table_header": ParagraphStyle("table_header", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=7.5, leading=9, textColor=colors.white),
        "table_cell": ParagraphStyle("table_cell", parent=styles["BodyText"], fontSize=7.5, leading=10, textColor=NAVY),
        "metric": ParagraphStyle("metric", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=NAVY, alignment=TA_CENTER),
        "metric_label": ParagraphStyle("metric_label", parent=styles["BodyText"], fontSize=7, leading=9, textColor=SLATE, alignment=TA_CENTER),
    }

    doc = BaseDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=17 * mm,
        bottomMargin=21 * mm,
        title=f"CompanyIQ Executive Report — {dataset.original_filename}",
        author="CompanyIQ",
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")
    doc.addPageTemplates([PageTemplate(id="report", frames=frame)])
    story: list[Any] = []

    story.extend([Spacer(1, 38 * mm), _p("COMPANYIQ", report_styles["cover_kicker"]), Spacer(1, 8 * mm), _p("Executive Business Report", report_styles["cover_title"]), _p(dataset.original_filename, report_styles["cover_subtitle"]), Spacer(1, 10 * mm), _p(f"Analysis date · {analysis_date.isoformat()}", report_styles["cover_subtitle"]), Spacer(1, 68 * mm), _p("Prepared from the uploaded dataset using deterministic CompanyIQ analytics and evidence-grounded Gemini interpretation.", report_styles["small"]), PageBreak()])

    story += _section("1. Dataset overview", report_styles)
    overview_rows = [
        ["Measure", "Value", "Scope"],
        ["Dataset", dataset.original_filename, f"{dataset.file_format.upper()} file"],
        ["Rows analyzed", _fmt(analysis.scope.analyzed_rows), f"of {_fmt(analysis.scope.total_rows)} stored rows"],
        ["Columns", _fmt(analysis.scope.total_columns), ", ".join(dataset.column_names[:8]) + (" …" if len(dataset.column_names) > 8 else "")],
        ["Detected category", analysis.classification.likely_category.title(), f"Confidence {_fmt(analysis.classification.category_confidence)}"],
        ["Analysis window", f"{analysis.scope.start_date or 'Full dataset'} → {analysis.scope.end_date or 'latest available'}", analysis.scope.date_column or "No date filter"],
    ]
    story.append(_table(overview_rows, [42 * mm, 45 * mm, 80 * mm], report_styles))

    story += _section("2. Executive summary", report_styles)
    story.append(_p(ai.executive_summary.text, report_styles["body"]))
    story.append(_p(ai.business_performance.text, report_styles["body"]))
    story.append(_p("This narrative is generated from verified CompanyIQ evidence. Exact figures are shown in the tables and charts below.", report_styles["small"]))

    story += _section("3. Data quality", report_styles)
    quality_metrics = [[_p("Overall score", report_styles["metric"]), _p("Quality level", report_styles["metric"]), _p("Missing values", report_styles["metric"]), _p("Duplicate rows", report_styles["metric"])] , [_p(f"{_fmt(quality.quality_score)} / 100", report_styles["metric_label"]), _p(quality.quality_level, report_styles["metric_label"]), _p(_fmt(quality.statistics.missing_values), report_styles["metric_label"]), _p(_fmt(quality.statistics.duplicate_rows), report_styles["metric_label"])]]
    metric_table = Table(quality_metrics, colWidths=[43 * mm] * 4)
    metric_table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), LIGHT_BLUE), ("BOX", (0, 0), (-1, -1), 0.4, BORDER), ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story.append(metric_table)
    story.append(Spacer(1, 3 * mm))
    story.append(_p(quality.accuracy_disclaimer, report_styles["small"]))
    if quality.issues:
        issue_rows = [["Severity", "Issue", "Affected", "Recommended action"]]
        issue_rows += [[issue.severity, issue.message, _fmt(issue.affected_count), issue.recommendation] for issue in quality.issues[:12]]
        story.append(_table(issue_rows, [22 * mm, 53 * mm, 20 * mm, 72 * mm], report_styles))
    else:
        story.append(_p("No calculated quality issues were identified within the configured checks.", report_styles["body"]))

    story += _section("4. Key performance indicators", report_styles)
    if analysis.kpis:
        kpi_rows = [["KPI", "Value", "Type", "Definition"]]
        kpi_rows += [[kpi.name, f"{_fmt(kpi.value)}{f' {kpi.unit}' if kpi.unit else ''}", kpi.kind.title(), kpi.explanation] for kpi in analysis.kpis[:18]]
        story.append(_table(kpi_rows, [42 * mm, 28 * mm, 24 * mm, 73 * mm], report_styles))
    else:
        story.append(_p("No supported business KPIs could be calculated from the available columns.", report_styles["body"]))

    story += _section("5. Statistical analysis and trends", report_styles)
    if analysis.time_trends:
        trend_rows = [["Measure", "Aggregation", "Frequency", "Latest change"]]
        trend_rows += [[trend.metric_column, trend.aggregation, trend.frequency, f"{_fmt(trend.latest_change_percent)}%" if trend.latest_change_percent is not None else "Not available"] for trend in analysis.time_trends[:12]]
        story.append(_table(trend_rows, [55 * mm, 33 * mm, 33 * mm, 46 * mm], report_styles))
    if analysis.correlations:
        story.append(Spacer(1, 3 * mm))
        correlation_rows = [["Variables", "Pearson correlation", "Paired observations"]]
        correlation_rows += [[f"{pair.left_column} × {pair.right_column}", _fmt(pair.coefficient), _fmt(pair.pair_count)] for pair in analysis.correlations[:10]]
        story.append(_table(correlation_rows, [90 * mm, 45 * mm, 32 * mm], report_styles))
    if analysis.patterns:
        story.append(Spacer(1, 3 * mm))
        story.append(_p("Observed patterns", report_styles["subsection"]))
        for pattern in analysis.patterns[:8]:
            story.append(_p(f"<b>{pattern.title}</b> — {pattern.explanation}", report_styles["body"]))

    story += _section("6. Business performance findings", report_styles)
    if business.findings:
        finding_rows = [["Category", "Finding", "Severity", "Metric", "Suggested action"]]
        finding_rows += [[finding.category, finding.title, finding.severity, f"{_fmt(finding.metric_value)}{f' {finding.metric_unit}' if finding.metric_unit else ''}", finding.suggested_action] for finding in business.findings[:15]]
        story.append(_table(finding_rows, [25 * mm, 43 * mm, 22 * mm, 25 * mm, 72 * mm], report_styles))
    else:
        story.append(_p("No ranked business findings were available for this dataset and analysis window.", report_styles["body"]))

    story += _section("7. Strengths, weaknesses, risks and opportunities", report_styles)
    if ai.findings:
        for finding in ai.findings:
            explanation = f" Possible explanation: {finding.possible_explanation}" if finding.possible_explanation else ""
            story.append(_p(f"<b>{finding.category.title()} · {finding.title}</b><br/>{finding.observed_fact}{explanation}", report_styles["body"]))
    else:
        story.append(_p("Gemini did not identify additional evidence-grounded themes beyond the deterministic findings.", report_styles["body"]))

    story += _section("8. Dynamic charts", report_styles)
    chart_flowables: list[Any] = []
    for chart in charts.charts[:6]:
        drawing = _chart_from_recommendation(chart)
        if drawing:
            chart_flowables += [drawing, Spacer(1, 4 * mm)]
    if not chart_flowables and analysis.time_trends:
        for trend in analysis.time_trends[:2]:
            drawing = _chart_drawing(f"{trend.metric_column} over time", [point.period for point in trend.points], [point.value for point in trend.points], "line")
            if drawing:
                chart_flowables += [drawing, Spacer(1, 4 * mm)]
    story.extend(chart_flowables or [_p("No chart could be safely generated from the available structured analysis.", report_styles["body"])])

    story += _section("9. AI-generated recommendations", report_styles)
    if ai.recommendations:
        recommendation_rows = [["Priority", "Recommendation", "Rationale"]]
        recommendation_rows += [[item.priority.title(), item.action, item.rationale] for item in ai.recommendations[:8]]
        story.append(_table(recommendation_rows, [25 * mm, 80 * mm, 60 * mm], report_styles))
    else:
        story.append(_p("No additional AI-generated recommendations were returned.", report_styles["body"]))

    story += _section("10. Limitations and data warnings", report_styles)
    limitations = list(dict.fromkeys([*analysis.analysis_notes, *business.limitations, *ai.limitations, quality.accuracy_disclaimer]))
    for limitation in limitations[:18]:
        story.append(_p(f"• {limitation}", report_styles["body"]))

    doc.build(story, canvasmaker=NumberedCanvas)
