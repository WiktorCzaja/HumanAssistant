from pathlib import Path
import os
import tempfile
from datetime import datetime
from xml.sax.saxutils import escape

from modules.safe_file import protect_file

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    PageBreak
)

from modules.health_report_charts import create_report_charts
from modules.health_report_repository import MEASUREMENT_LABELS
from modules.health_journal_repository import JOURNAL_TYPES


GREEN = colors.HexColor("#246b60")
LIGHT = colors.HexColor("#edf4f2")
BORDER = colors.HexColor("#b8d0c8")
DARK = colors.HexColor("#20352f")


def register_fonts():

    directory = (
        Path(__file__).resolve().parent.parent
        / "assets" / "fonts"
    )

    pdfmetrics.registerFont(
        TTFont("HARegular", str(directory / "DejaVuSans.ttf"))
    )

    pdfmetrics.registerFont(
        TTFont("HABold", str(directory / "DejaVuSans-Bold.ttf"))
    )


def format_number(value):

    if value is None:
        return "Brak danych"

    return f"{value:g}".replace(".", ",")


def format_date(value):

    return datetime.fromisoformat(value).strftime("%d.%m.%Y")


def format_datetime(value):

    if not value:
        return "Brak"

    return datetime.fromisoformat(value).strftime(
        "%d.%m.%Y %H:%M"
    )


REPORT_SECTIONS = {
    "statistics": "Statystyki pomiarów",
    "charts": "Wykresy zdrowotne",
    "measurements": "Szczegółowe pomiary",
    "journal": "Dziennik zdrowia",
    "medications": "Historia przyjmowania leków"
}


def validate_sections(sections=None):

    if sections is None:
        return set(REPORT_SECTIONS)

    if isinstance(sections, str):
        raise ValueError("Nieprawidłowy format sekcji.")

    try:
        selected = set(sections)
    except TypeError as error:
        raise ValueError("Nieprawidłowy format sekcji.") from error

    if not selected:
        raise ValueError("Wybierz przynajmniej jedną sekcję.")

    if selected - set(REPORT_SECTIONS):
        raise ValueError("Nieznana sekcja raportu.")

    return selected


def _build_health_pdf(
    data, filename, patient_name="", sections=None
):

    selected = validate_sections(sections)

    section_numbers = {
        key: index
        for index, key in enumerate(
            (key for key in REPORT_SECTIONS if key in selected),
            start=1
        )
    }

    def section_title(key):
        return f"{section_numbers[key]}. {REPORT_SECTIONS[key]}"


    register_fonts()

    styles = {
        "title": ParagraphStyle(
            "ReportTitle",
            fontName="HABold",
            fontSize=24,
            leading=30,
            textColor=GREEN,
            spaceAfter=12
        ),
        "heading": ParagraphStyle(
            "ReportHeading",
            fontName="HABold",
            fontSize=13,
            leading=18,
            textColor=GREEN,
            spaceBefore=14,
            spaceAfter=8,
            keepWithNext=True
        ),
        "body": ParagraphStyle(
            "ReportBody",
            fontName="HARegular",
            fontSize=10,
            leading=15,
            textColor=DARK,
            spaceAfter=6
        ),
        "cell": ParagraphStyle(
            "ReportCell",
            fontName="HARegular",
            fontSize=8,
            leading=11,
            textColor=DARK,
            splitLongWords=True
        ),
        "header": ParagraphStyle(
            "ReportHeader",
            fontName="HABold",
            fontSize=8,
            leading=11,
            textColor=colors.white
        ),
        "center": ParagraphStyle(
            "ReportCenter",
            fontName="HARegular",
            fontSize=10,
            leading=14,
            alignment=TA_CENTER,
            textColor=DARK
        )
    }

    document = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title="Raport zdrowotny",
        author="Human Assistant"
    )

    story = []

    def paragraph(text, style="body"):

        safe = escape(str(text)).replace("\n", "<br/>")

        return Paragraph(safe, styles[style])

    def heading(text):

        story.append(paragraph(text, "heading"))

    def add_table(headers, rows, widths):

        if not rows:
            story.append(paragraph("Brak danych w wybranym okresie."))
            return

        content = [
            [paragraph(value, "header") for value in headers]
        ]

        for row in rows:
            content.append([
                paragraph(value, "cell") for value in row
            ])

        table = Table(
            content,
            colWidths=[width * mm for width in widths],
            repeatRows=1,
            splitByRow=1,
            splitInRow=1
        )

        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), GREEN),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, LIGHT]),
            ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4)
        ]))

        story.append(table)
        story.append(Spacer(1, 8))

    story.append(paragraph("Human Assistant", "title"))
    story.append(paragraph("Technologia w służbie człowieka"))
    story.append(paragraph("Raport zdrowotny", "title"))

    if patient_name.strip():
        story.append(paragraph(
            "Imię i nazwisko: " + patient_name.strip()
        ))

    story.append(paragraph(
        "Okres raportu: "
        + format_date(data["start_date"])
        + " do "
        + format_date(data["end_date"])
    ))

    story.append(paragraph(
        "Data utworzenia: "
        + datetime.now().strftime("%d.%m.%Y %H:%M")
    ))

    heading("Podsumowanie")

    summary = data["summary"]
    summary_fields = []

    if selected & {"statistics", "charts", "measurements"}:
        summary_fields.append(
            ("Liczba pomiarów", "measurement_count")
        )

    if "journal" in selected:
        summary_fields.append(
            ("Wpisy dziennika", "journal_count")
        )

    if "medications" in selected:
        summary_fields.extend([
            ("Zapisy historii leków", "medication_count"),
            ("Potwierdzone dawki", "confirmed_count"),
            ("Anulowane potwierdzenia", "cancelled_count")
        ])

    for label, key in summary_fields:
        story.append(paragraph(
            f"{label}: {summary[key]}"
        ))

    if "statistics" in selected:
        heading(section_title("statistics"))

        rows = []

        for row in data["measurement_statistics"]:

            rows.append([
                row["label"],
                row["unit"],
                row["count"],
                format_number(row["minimum"]),
                format_number(row["average"]),
                format_number(row["maximum"])
            ])

        add_table(
            ["Pomiar", "Jednostka", "Liczba",
             "Minimum", "Średnia", "Maksimum"],
            rows,
            [55, 25, 19, 27, 27, 27]
        )

    if "charts" in selected:
        charts = create_report_charts(data)

        if not charts:
            heading(section_title("charts"))
            story.append(paragraph("Brak pomiarów do wyświetlenia."))

        if charts:

            story.append(PageBreak())
            heading(section_title("charts"))

            for index, chart in enumerate(charts):

                if index > 0 and index % 2 == 0:
                    story.append(PageBreak())
                    heading("Wykresy zdrowotne (ciąg dalszy)")

                image = Image(
                    chart["image"],
                    width=168 * mm,
                    height=96 * mm
                )

                image.hAlign = "CENTER"

                story.append(image)
                story.append(Spacer(1, 6 * mm))

            if selected & {"measurements", "journal", "medications"}:
                story.append(PageBreak())

    if "measurements" in selected:
        heading(section_title("measurements"))

        rows = []

        for row in data["measurements"]:

            value = format_number(row["value"])

            if row["second_value"] is not None:
                value += " / " + format_number(row["second_value"])

            rows.append([
                format_datetime(row["measured_at"]),
                MEASUREMENT_LABELS.get(
                    row["measurement_type"],
                    row["measurement_type"]
                ),
                value,
                row["unit"],
                row["notes"]
            ])

        add_table(
            ["Data i godzina", "Pomiar", "Wartość",
             "Jednostka", "Notatki"],
            rows,
            [32, 38, 25, 22, 63]
        )

    if "journal" in selected:
        heading(section_title("journal"))

        rows = []

        for row in data["journal"]:

            duration = row["duration_minutes"]

            if duration is None:
                duration_text = "Nie dotyczy"
            else:
                hours, minutes = divmod(duration, 60)
                duration_text = f"{hours} godz. {minutes} min"

            rating = row["rating"]

            rows.append([
                format_date(row["entry_date"]),
                JOURNAL_TYPES.get(
                    row["entry_type"], row["entry_type"]
                ),
                f"{rating}/10" if rating is not None else "Brak",
                duration_text,
                row["description"]
            ])

        add_table(
            ["Data", "Kategoria", "Ocena", "Czas snu", "Notatki"],
            rows,
            [25, 32, 18, 30, 75]
        )

    if "medications" in selected:
        heading(section_title("medications"))

        rows = []

        for row in data["medications"]:

            if row["cancelled_at"]:
                status = "Anulowano potwierdzenie"
            elif row["confirmed_at"]:
                status = "Potwierdzono"
            else:
                status = "Brak potwierdzenia"

            rows.append([
                format_date(row["scheduled_date"])
                + " " + row["scheduled_time"],
                row["medication_name"],
                row["strength"],
                row["dosage"],
                format_datetime(row["confirmed_at"]),
                format_datetime(row["cancelled_at"]),
                status
            ])

        add_table(
            ["Termin", "Lek", "Moc", "Dawka",
             "Potwierdzono", "Anulowano", "Status"],
            rows,
            [27, 29, 17, 22, 28, 28, 29]
        )

        story.append(paragraph(
            "Historia zawiera zapisane potwierdzenia i ich "
            "anulowania. Nie stanowi pełnego wykazu "
            "wszystkich zaplanowanych dawek."
        ))

    story.append(Spacer(1, 10))

    story.append(paragraph(
        "Raport ma charakter informacyjny. "
        "Nie stanowi diagnozy i nie zastępuje "
        "konsultacji lekarskiej."
    ))

    def footer(canvas, doc):

        canvas.saveState()
        canvas.setStrokeColor(BORDER)
        canvas.line(
            15 * mm, 16 * mm,
            195 * mm, 16 * mm
        )

        canvas.setFont("HARegular", 8)
        canvas.setFillColor(DARK)

        canvas.drawString(
            15 * mm, 11 * mm,
            "Human Assistant 1.0"
        )

        canvas.drawRightString(
            195 * mm, 11 * mm,
            f"Strona {doc.page}"
        )

        canvas.restoreState()

    document.build(
        story,
        onFirstPage=footer,
        onLaterPages=footer
    )

    return Path(filename)


def generate_health_pdf(
    data, filename, patient_name="", sections=None
):

    selected = validate_sections(sections)

    target = Path(filename).expanduser().absolute()

    if target.suffix.lower() != ".pdf":
        raise ValueError("Plik musi mieć rozszerzenie PDF.")

    if not target.parent.is_dir():
        raise FileNotFoundError("Katalog docelowy nie istnieje.")

    fd, temporary_name = tempfile.mkstemp(
        prefix=".human_assistant_",
        suffix=".pdf",
        dir=target.parent
    )

    temporary = Path(temporary_name)

    try:
        os.close(fd)

        _build_health_pdf(
            data,
            temporary,
            patient_name,
            selected
        )

        with temporary.open("rb+") as file:

            if file.read(5) != b"%PDF-":
                raise ValueError("Nieprawidłowy plik PDF.")

            protect_file(file)
            os.fsync(file.fileno())

        os.replace(temporary, target)

        return target

    finally:
        temporary.unlink(missing_ok=True)
