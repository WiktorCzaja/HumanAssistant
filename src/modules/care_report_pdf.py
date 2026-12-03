from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    LongTable,
    TableStyle
)

from modules.care_task import CARE_TASK_CATEGORIES
from modules.care_history import CARE_HISTORY_STATUSES


FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

GREEN = colors.HexColor("#246b60")
LIGHT = colors.HexColor("#edf4f2")
DARK = colors.HexColor("#20352f")


def register_fonts():

    pdfmetrics.registerFont(
        TTFont(
            "CareRegular",
            str(FONT_DIR / "DejaVuSans.ttf")
        )
    )

    pdfmetrics.registerFont(
        TTFont(
            "CareBold",
            str(FONT_DIR / "DejaVuSans-Bold.ttf")
        )
    )


def page_footer(canvas, doc):

    canvas.saveState()
    canvas.setStrokeColor(GREEN)
    canvas.line(18 * mm, 18 * mm, 192 * mm, 18 * mm)

    canvas.setFont("CareRegular", 8)
    canvas.setFillColor(DARK)

    canvas.drawString(
        18 * mm, 13 * mm,
        "Human Assistant | Dokument poufny"
    )

    canvas.drawRightString(
        192 * mm, 13 * mm,
        f"Strona {doc.page}"
    )

    canvas.restoreState()


def generate_care_report_pdf(data):

    register_fonts()

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=24 * mm,
        title=data["title"],
        author="Human Assistant"
    )

    styles = {
        "title": ParagraphStyle(
            "CareTitle",
            fontName="CareBold",
            fontSize=20,
            leading=26,
            textColor=GREEN,
            spaceAfter=12
        ),
        "heading": ParagraphStyle(
            "CareHeading",
            fontName="CareBold",
            fontSize=13,
            leading=18,
            textColor=GREEN,
            spaceBefore=14,
            spaceAfter=8,
            keepWithNext=True
        ),
        "body": ParagraphStyle(
            "CareBody",
            fontName="CareRegular",
            fontSize=10,
            leading=15,
            textColor=DARK,
            spaceAfter=5
        ),
        "cell": ParagraphStyle(
            "CareCell",
            fontName="CareRegular",
            fontSize=9,
            leading=13,
            textColor=DARK
        ),
        "header": ParagraphStyle(
            "CareHeader",
            fontName="CareBold",
            fontSize=9,
            leading=13,
            textColor=colors.white
        )
    }

    story = []

    def paragraph(value, style="body"):

        text = escape(
            str(value if value is not None else "")
        )

        text = text.replace("\n", "<br/>")

        return Paragraph(text, styles[style])

    def add(value, style="body"):
        story.append(paragraph(value, style))

    def heading(value):
        add(value, "heading")

    def field(label, value):

        if value:
            add(f"{label}: {value}")

    def table(headers, rows, widths):

        if not rows:
            add("Brak danych.")
            return

        content = [
            [paragraph(value, "header") for value in headers]
        ]

        content.extend(
            [paragraph(value, "cell") for value in row]
            for row in rows
        )

        result = LongTable(
            content,
            colWidths=[width * mm for width in widths],
            repeatRows=1,
            splitByRow=1,
            splitInRow=1
        )

        result.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), GREEN),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, LIGHT]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1),
             0.3, colors.HexColor("#b8d0c8")),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6)
        ]))

        story.append(result)
        story.append(Spacer(1, 5 * mm))

    profile = data["profile"]
    stats = data["statistics"]

    add("Human Assistant", "title")
    add(data["title"], "heading")

    field("Podopieczny", profile["name"])
    field("Data sporządzenia", data["generated_at"])
    field(
        "Zakres raportu",
        f'{data["start_date"]} do {data["end_date"]}'
    )

    if data["report_type"] == "complete":

        heading("Profil podopiecznego")

        field("Data urodzenia", profile.get("birth_date"))
        field("Adres", profile.get("address"))
        field("Telefon", profile.get("phone"))

        levels = {
            "unspecified": "Nie określono",
            "none": "Brak",
            "mild": "Lekki",
            "moderate": "Umiarkowany",
            "severe": "Znaczny"
        }

        field(
            "Stopień niepełnosprawności",
            levels.get(
                profile.get("disability"),
                "Nie określono"
            )
        )

        heading("Informacje zdrowotne")
        add(profile.get("health_information") or "Brak danych.")

        heading("Potrzeby opiekuńcze")
        add(profile.get("care_requirements") or "Brak danych.")

        heading("Uwagi dotyczące podopiecznego")
        add(profile.get("notes") or "Brak danych.")

    heading("Statystyki opieki")

    table(
        ["Parametr", "Wartość"],
        [
            ["Wszystkie wpisy historii", stats["total"]],
            ["Wykonane", stats["completed"]],
            ["Częściowo wykonane", stats["partial"]],
            ["Pominięte", stats["skipped"]],
            ["Niewykonane", stats["not_completed"]],
            ["Łączny czas opieki",
             f'{stats["duration_minutes"]} min'],
            ["Odsetek wykonanych wpisów",
             f'{stats["completion_percent"]}%'
             if stats["total"] else "Brak wpisów"]
        ],
        [124, 50]
    )

    if data["report_type"] == "daily":

        heading("Harmonogram dnia")

        table(
            ["Godzina", "Czynność", "Kategoria"],
            [
                [
                    item["scheduled_time"],
                    item["task_name"],
                    CARE_TASK_CATEGORIES.get(
                        item["task_category"],
                        item["task_category"]
                    )
                ]
                for item in data["schedule"]
            ],
            [25, 99, 50]
        )

    heading("Historia opieki")

    add(
        "Zakres historii według terminu czynności. "
        "Jeżeli nie określono terminu, "
        "uwzględniana jest data zapisu."
    )

    table(
        ["Termin i zapis", "Czynność", "Status", "Minuty"],
        [
            [
                "Termin:\\n"
                + (
                    item["scheduled_at"].replace("T", " ")
                    if item.get("scheduled_at")
                    else "Nie określono"
                )
                + "\\nZapis:\\n"
                + item["recorded_at"].replace("T", " "),
                item["task_name"],
                CARE_HISTORY_STATUSES.get(
                    item["status"],
                    item["status"]
                ),
                item["duration_minutes"]
            ]
            for item in data["history"]
        ],
        [48, 66, 40, 20]
    )

    for item in data["history"]:

        if item.get("notes") or item.get("caregiver"):

            heading(item["task_name"])
            field(
                "Termin",
                item.get("scheduled_at", "").replace("T", " ")
                or "Nie określono"
            )

            field(
                "Data zapisu",
                item["recorded_at"].replace("T", " ")
            )

            field(
                "Źródło wpisu",
                "Harmonogram"
                if item.get("schedule_id")
                else "Wpis ręczny"
            )
            field("Opiekun", item.get("caregiver"))
            field("Uwagi", item.get("notes"))

    if data["report_type"] == "complete":

        heading("Czynności opiekuńcze")

        table(
            ["Czynność", "Kategoria", "Stan"],
            [
                [
                    item["name"],
                    CARE_TASK_CATEGORIES.get(
                        item["category"],
                        item["category"]
                    ),
                    "Aktywna" if item["active"]
                    else "Archiwalna"
                ]
                for item in data["tasks"]
            ],
            [84, 55, 35]
        )

        heading("Kontakty")

        if not data["contacts"]:
            add("Brak kontaktów.")

        for item in data["contacts"]:

            heading(item["name"])

            field("Specjalizacja", item.get("specialization"))
            field("Instytucja", item.get("institution"))
            field("Telefon", item.get("phone"))
            field("E-mail", item.get("email"))
            field("Adres", item.get("address"))
            field("Uwagi", item.get("notes"))

        heading("Notatki")

        if not data["notes"]:
            add("Brak notatek.")

        for item in data["notes"]:

            heading(item["title"])
            field("Data", item["note_date"])
            add(item["content"])

    heading("Informacja o poufności")

    add(
        "Dokument zawiera dane osobowe i może zawierać "
        "informacje dotyczące zdrowia. "
        "Należy chronić go przed dostępem osób "
        "nieuprawnionych."
    )

    try:

        doc.build(
            story,
            onFirstPage=page_footer,
            onLaterPages=page_footer
        )

        return buffer.getvalue()

    finally:

        buffer.close()
