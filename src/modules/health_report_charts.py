from io import BytesIO
from datetime import datetime, timedelta

from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.dates import AutoDateLocator, DateFormatter
from matplotlib.ticker import FuncFormatter


GREEN = "#246b60"
BLUE = "#3976a8"
LIGHT = "#edf4f2"
DARK = "#20352f"


CHART_TYPES = [
    ("blood_pressure", "mmHg", "Ciśnienie tętnicze"),
    ("pulse", "ud./min", "Tętno"),
    ("glucose", "mg/dl", "Glukoza (mg/dl)"),
    ("glucose", "mmol/l", "Glukoza (mmol/l)"),
    ("weight", "kg", "Masa ciała"),
    ("height", "cm", "Wzrost"),
    ("spo2", "%", "Saturacja"),
    ("temperature", "°C", "Temperatura")
]


def create_report_charts(data):

    charts = []

    for kind, unit, title in CHART_TYPES:

        rows = [
            row for row in data["measurements"]
            if row["measurement_type"] == kind
            and row["unit"] == unit
        ]

        if not rows:
            continue

        rows.sort(key=lambda row: row["measured_at"])

        dates = [
            datetime.fromisoformat(row["measured_at"])
            for row in rows
        ]

        values = [row["value"] for row in rows]

        figure = Figure(
            figsize=(7.0, 4.0),
            dpi=300,
            facecolor="white"
        )

        FigureCanvasAgg(figure)

        ax = figure.add_subplot(111)
        ax.set_facecolor(LIGHT)

        ax.plot(
            dates,
            values,
            color=GREEN,
            linewidth=2,
            marker="o",
            markersize=4,
            label=(
                "Skurczowe"
                if kind == "blood_pressure"
                else title
            )
        )

        if kind == "blood_pressure":

            second_dates = []
            second_values = []

            for row, measured_at in zip(rows, dates):

                if row["second_value"] is not None:
                    second_dates.append(measured_at)
                    second_values.append(row["second_value"])

            if second_values:

                ax.plot(
                    second_dates,
                    second_values,
                    color=BLUE,
                    linewidth=2,
                    marker="s",
                    markersize=4,
                    label="Rozkurczowe"
                )

            ax.legend(
                loc="best",
                fontsize=9
            )

        ax.set_title(
            title,
            fontsize=14,
            fontweight="bold",
            color=GREEN,
            pad=12
        )

        ax.set_ylabel(unit, color=DARK)
        ax.set_xlabel("Data pomiaru", color=DARK)

        ax.grid(
            True,
            alpha=0.25,
            color=GREEN
        )

        ax.tick_params(
            axis="both",
            labelsize=9,
            colors=DARK
        )

        ax.yaxis.set_major_formatter(
            FuncFormatter(
                lambda value, pos:
                f"{value:g}".replace(".", ",")
            )
        )

        ax.xaxis.set_major_locator(
            AutoDateLocator(minticks=3, maxticks=7)
        )

        ax.xaxis.set_major_formatter(
            DateFormatter("%d.%m.%Y\n%H:%M")
        )

        if min(dates) == max(dates):

            ax.set_xlim(
                dates[0] - timedelta(hours=12),
                dates[0] + timedelta(hours=12)
            )

        else:
            ax.margins(x=0.05)

        ax.margins(y=0.15)

        for spine in ax.spines.values():
            spine.set_color("#b8d0c8")

        figure.tight_layout(pad=1.5)

        buffer = BytesIO()

        figure.savefig(
            buffer,
            format="png",
            dpi=300,
            facecolor="white"
        )

        buffer.seek(0)

        charts.append({
            "title": title,
            "image": buffer
        })

        figure.clear()

    return charts
