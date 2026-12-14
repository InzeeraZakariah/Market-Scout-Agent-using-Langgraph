import os
import re
from datetime import datetime
from xml.sax.saxutils import escape
from typing import Any, Dict, List
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,KeepTogether

#  PDF configuration
REPORT_DIR = "reports"

os.makedirs(REPORT_DIR, exist_ok=True)

# Convert values into PDF-friendly text.
def convert_text(value: Any, default: str = "Not available") -> str:
    return default if value is None or value == "" else escape(str(value))

# Format numeric values with commas.
def format_number(value: Any) -> str:
    if value is None:
        return "Not available"
    try:
        return f"{float(value):,.2f}".rstrip("0").rstrip(".")
    except (ValueError, TypeError):
        return "Not available"

#  Format salary with its currency.
def format_salary(value: Any, currency: str) -> str:
    return "Not available" if value is None else f"{convert_text(currency)} {format_number(value)}"

def get_report_data(report: Any) -> Dict[str, Any]:
    if hasattr(report, "model_dump"):
        return report.model_dump()
    
    if isinstance(report, dict):
        return report

    raise TypeError("Report must be a MarketAnalysisReport or dictionary.")

#  PDF styles
def create_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        fontSize=23,
        leading=29,
        textColor=colors.HexColor("#123B56"),
        alignment=TA_CENTER,
        spaceAfter=10
    ))

    styles.add(ParagraphStyle(
        name="Subtitle",
        parent=styles["Normal"],
        fontSize=10,
        leading=15,
        textColor=colors.HexColor("#536575"),
        alignment=TA_CENTER,
        spaceAfter=8
    ))

    styles.add(ParagraphStyle(
        name="SectionHeading",
        parent=styles["Heading2"],
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#123B56"),
        spaceBefore=14,
        spaceAfter=8
    ))

    styles.add(ParagraphStyle(
        name="SubHeading",
        parent=styles["Heading3"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#245B78"),
        spaceBefore=8,
        spaceAfter=5
    ))

    styles.add(ParagraphStyle(
        name="BodyTextCustom",
        parent=styles["BodyText"],
        fontSize=9,
        leading=14,
        alignment=TA_LEFT,
        spaceAfter=6
    ))

    styles.add(ParagraphStyle(
        name="SmallText",
        parent=styles["Normal"],
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#536575")
    ))

    styles.add(ParagraphStyle(
        name="TableHeader",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        textColor=colors.white
    ))

    styles.add(ParagraphStyle(
        name="TableCell",
        parent=styles["Normal"],
        fontSize=8,
        leading=11
    ))

    return styles

# Reusable table generator
def create_table(data: List[List[Any]],col_widths=None):
    table = Table(data,colWidths=col_widths,repeatRows=1,hAlign="LEFT")

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0),
         colors.HexColor("#123B56")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4,
         colors.HexColor("#D6DEE5")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#F3F6F8")])
    ]))

    return table

# Footer and page numbers
def add_page_footer(canvas, document):
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(colors.HexColor("#D6DEE5"))
    canvas.line(18 * mm,15 * mm,width - 18 * mm,15 * mm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(18 * mm,10 * mm,"Talent Market Scout | Market Research Report")
    canvas.drawRightString(width - 18 * mm,10 * mm,f"Page {document.page}")
    canvas.restoreState()

#  Executive summary
def add_executive_summary(story,report,styles):
    story.append(Paragraph("Executive Summary",styles["SectionHeading"]))
    story.append(Paragraph(convert_text(report.get("summary")),styles["BodyTextCustom"]))
    demand = report.get("demand", {})

    summary_data = [
        [
            Paragraph("Metric", styles["TableHeader"]),
            Paragraph("Value", styles["TableHeader"])
        ],
        [
            Paragraph("Analysed job postings", styles["TableCell"]),
            Paragraph(format_number(demand.get("total_postings")),styles["TableCell"])
        ],
        [
            Paragraph("Recent postings", styles["TableCell"]),
            Paragraph(format_number(demand.get("recent_postings")),styles["TableCell"])
        ]
    ]

    story.append(create_table(summary_data,col_widths=[85 * mm, 85 * mm]))
    story.append(Spacer(1, 8))

#  Job demand analysis
def add_demand_analysis(story,report,styles):
    demand = report.get("demand", {})
    story.append(Paragraph("Job Demand Analysis",styles["SectionHeading"]))
    story.append(Paragraph(convert_text(demand.get("demand_summary")),styles["BodyTextCustom"]))
    employers = demand.get("top_employers", [])
    if employers:
        story.append(Paragraph("Top Hiring Companies",styles["SubHeading"]))

        data = [[
            Paragraph("Company", styles["TableHeader"]),
            Paragraph("Position", styles["TableHeader"])
        ]]

        for index, company in enumerate(employers, start=1):
            data.append([
                Paragraph(convert_text(company),styles["TableCell"]),
                Paragraph(str(index),styles["TableCell"])
            ])

        story.append(create_table(data,col_widths=[130 * mm, 40 * mm]))

    story.append(Spacer(1, 8))

#  Compensation analysis
def add_compensation_analysis(story,report,styles):
    compensation = report.get("compensation", {})
    currency = compensation.get("currency", "INR")
    story.append(Paragraph("Compensation Analysis",styles["SectionHeading"]))
    salary_data = [
        [
            Paragraph("Salary Metric", styles["TableHeader"]),
            Paragraph("Value", styles["TableHeader"])
        ],
        [
            Paragraph("Minimum salary", styles["TableCell"]),
            Paragraph(format_salary(compensation.get("minimum_salary"),currency),styles["TableCell"])
        ],
        [
            Paragraph("Maximum salary", styles["TableCell"]),
            Paragraph(format_salary(compensation.get("maximum_salary"),currency),styles["TableCell"])
        ],
        [
            Paragraph("Median salary", styles["TableCell"]),
            Paragraph(format_salary(compensation.get("median_salary"),currency),styles["TableCell"])
        ],
        [
            Paragraph("Q1 salary", styles["TableCell"]),
            Paragraph(format_salary(compensation.get("q1_salary"),currency),styles["TableCell"])
        ],
        [
            Paragraph("Q3 salary", styles["TableCell"]),
            Paragraph(format_salary(compensation.get("q3_salary"),currency),styles["TableCell"])
        ],
        [
            Paragraph("Salary disclosure", styles["TableCell"]),
            Paragraph(f"{format_number(compensation.get('salary_disclosure_percentage'))}%",styles["TableCell"])
        ],
        [
            Paragraph("Salary period", styles["TableCell"]),
            Paragraph(convert_text(compensation.get("salary_period")),styles["TableCell"])
        ]
    ]

    story.append(create_table(salary_data,col_widths=[85 * mm, 85 * mm]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(convert_text(compensation.get("salary_summary")),styles["BodyTextCustom"]))

#  Skills analysis
def add_skills_analysis(story,report,styles):
    skills = report.get("skills", {})
    story.append(Paragraph("Skills Demand Analysis",styles["SectionHeading"]))
    story.append(Paragraph(convert_text(skills.get("skills_summary")),styles["BodyTextCustom"]))
    technical_skills = skills.get("technical_skills", [])
    other_skills = skills.get("other_skills", [])

    for heading, skill_list in [("Technical Skills", technical_skills),("Other Skills", other_skills)]:
        if not skill_list:
            continue

        story.append(Paragraph(heading,styles["SubHeading"]))

        data = [[
            Paragraph("Skill", styles["TableHeader"]),
            Paragraph("Postings", styles["TableHeader"]),
            Paragraph("Demand (%)", styles["TableHeader"])
        ]]

        for skill in skill_list:
            data.append([
                Paragraph(convert_text(skill.get("skill_name")),styles["TableCell"]),
                Paragraph(str(skill.get("posting_count", 0)),styles["TableCell"]),
                Paragraph(f"{format_number(skill.get('percentage'))}%",styles["TableCell"])
            ])

        story.append(create_table(data,col_widths=[80 * mm, 45 * mm, 45 * mm]))

    story.append(Spacer(1, 8))

#  Market insights
def add_market_insights(story, report,styles):
    insights = report.get("insights", [])

    story.append(Paragraph("Market Insights",styles["SectionHeading"]))

    if not insights:
        story.append(Paragraph("No additional market insights were generated.",styles["BodyTextCustom"]))
        return

    for index, insight in enumerate(insights, start=1):
        content = [
            Paragraph(
                f"<b>{index}. {convert_text(insight.get('finding'))}</b>",
                styles["BodyTextCustom"]
            ),
            Paragraph(
                f"Confidence: {convert_text(insight.get('confidence'))}",
                styles["SmallText"]
            ),
            Paragraph(
                convert_text(insight.get("rationale")),
                styles["BodyTextCustom"]
            ),
            Paragraph(
                f"Evidence count: {insight.get('evidence_count', 0)} "
                f"of {insight.get('total_postings', 0)} analysed postings",
                styles["SmallText"]
            ),
            Spacer(1, 8)
        ]

        story.append(KeepTogether(content))


#  Hiring recommendations
def add_recommendations(story,report,styles):
    recommendations = report.get("recommendations", {})
    story.append(Paragraph("Hiring Recommendations",styles["SectionHeading"]))
    story.append(Paragraph(
        "<b>Suggested Job Title:</b> "
        + convert_text(
            recommendations.get("suggested_job_title")
        ),
        styles["BodyTextCustom"]
    ))

    currency = recommendations.get("currency", "INR")
    salary_min = recommendations.get("recommended_salary_min")
    salary_max = recommendations.get("recommended_salary_max")

    if salary_min is not None or salary_max is not None:
        salary_range = (f"{format_salary(salary_min, currency)} - "f"{format_salary(salary_max, currency)}")
        story.append(Paragraph(
            f"<b>Recommended Salary Range:</b> "
            f"{salary_range}",
            styles["BodyTextCustom"]
        ))

    essential_skills = recommendations.get("essential_skills", [])
    desirable_skills = recommendations.get("desirable_skills", [])
    story.append(Paragraph("<b>Essential Skills</b>",styles["SubHeading"]))

    if essential_skills:
        for skill in essential_skills:
            story.append(Paragraph(f"• {convert_text(skill)}",styles["BodyTextCustom"]))
    else:
        story.append(Paragraph("Not specified.",styles["BodyTextCustom"]))

    story.append(Paragraph("<b>Desirable Skills</b>",styles["SubHeading"]))

    if desirable_skills:
        for skill in desirable_skills:
            story.append(Paragraph(f"• {convert_text(skill)}",styles["BodyTextCustom"]))
    else:
        story.append(Paragraph("Not specified.",styles["BodyTextCustom"]))

    story.append(Paragraph("<b>Hiring Strategy</b>",styles["SubHeading"]))
    story.append(Paragraph(convert_text(recommendations.get("hiring_strategy")),styles["BodyTextCustom"]))

# 1 Hiring outlook
def add_hiring_outlook(story,report,styles):
    outlook = report.get("hiring_outlook", {})
    story.append(Paragraph("Hiring Outlook",styles["SectionHeading"]))
    story.append(Paragraph(f"<b>Status:</b> "f"{convert_text(outlook.get('status'))}",styles["BodyTextCustom"]))
    story.append(Paragraph(convert_text(outlook.get("reason")),styles["BodyTextCustom"]))

    if outlook.get("is_estimated"):
        story.append(Paragraph(
            "Note: This outlook is an estimate based on "
            "the available collected job postings.",
            styles["SmallText"]
        ))

#  Data limitations and execution notes
def add_run_notes(story,report,styles):
    notes = report.get("run_notes", {})

    story.append(Paragraph("Research Methodology and Limitations",styles["SectionHeading"]))

    metadata = [
        ("Postings analysed", notes.get("postings_analysed")),
        ("Duplicates removed", notes.get("duplicates_removed")),
        ("Search attempts", notes.get("search_attempts"))
    ]

    for label, value in metadata:
        story.append(Paragraph(f"<b>{label}:</b> {convert_text(value, '0')}",styles["BodyTextCustom"]))

    assumptions = notes.get("assumptions", [])
    limitations = notes.get("limitations", [])

    for heading, items in [("Assumptions", assumptions),("Limitations", limitations)]:
        story.append(Paragraph(heading,styles["SubHeading"]))

        if items:
            for item in items:
                story.append(Paragraph(f"• {convert_text(item)}",styles["BodyTextCustom"]))
        else:
            story.append(Paragraph("None recorded.",styles["BodyTextCustom"]))


# Main PDF generation used by langgraph
def generate_market_report_pdf(report: Any,output_path: str = None) -> str:
    report_data = get_report_data(report)
    role = report_data.get("role", "Talent Market")
    location = report_data.get("location", "Unknown")

    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_role = re.sub(r"[^a-zA-Z0-9_-]+","_",role)
        filename = (f"{safe_role}_Market_Report_{timestamp}.pdf")
        output_path = os.path.join(REPORT_DIR,filename)

    os.makedirs(os.path.dirname(output_path) or ".",exist_ok=True)

    styles = create_styles()
    document = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=22 * mm,
        title=f"{role} Talent Market Report",
        author="Talent Market Scout"
    )

    story = []
    story.append(Spacer(1, 30 * mm))
    story.append(Paragraph("TALENT MARKET SCOUT",styles["ReportTitle"]))
    story.append(Paragraph("Talent Market Research Report",styles["Subtitle"]))
    story.append(Spacer(1, 15 * mm))
    story.append(Paragraph(f"<b>Job Role:</b> {convert_text(role)}",styles["BodyTextCustom"]))
    story.append(Paragraph(f"<b>Location:</b> {convert_text(location)}",styles["BodyTextCustom"]))
    story.append(Paragraph(f"<b>Generated On:</b> "f"{datetime.now().strftime('%d %B %Y, %I:%M %p')}",styles["BodyTextCustom"]))
    story.append(Spacer(1, 20 * mm))
    story.append(Paragraph(
        "This report presents an evidence-based analysis "
        "of collected job postings, compensation information, "
        "skill demand, employer activity, and hiring recommendations.",
        styles["BodyTextCustom"]
    ))
    story.append(PageBreak())
    # Report sections.
    add_executive_summary(story, report_data, styles)
    add_demand_analysis(story, report_data, styles)
    add_compensation_analysis(story, report_data, styles)
    add_skills_analysis(story, report_data, styles)
    add_market_insights(story, report_data, styles)
    add_recommendations(story, report_data, styles)
    add_hiring_outlook(story, report_data, styles)
    add_run_notes(story, report_data, styles)

    # Generate PDF.
    document.build(story,onFirstPage=add_page_footer,onLaterPages=add_page_footer)

    return os.path.abspath(output_path)
