"""Build the final IE3081 report from the measured replication outputs."""

import csv
import os
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from analyze import LABELS, RESULTS, ROOT

NAVY = colors.HexColor("#142C42")
TEAL = colors.HexColor("#007F76")
GRAY = colors.HexColor("#465A6B")
PALE = colors.HexColor("#EDF4F7")
GRID = colors.HexColor("#D9E4E9")
WIDTH = A4[0] - 88


def read_csv(file):
    with (RESULTS / file).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def styles():
    windir = Path(os.environ.get("WINDIR", "C:/Windows"))
    pdfmetrics.registerFont(TTFont("Body", str(windir / "Fonts/arial.ttf")))
    pdfmetrics.registerFont(TTFont("Heading", str(windir / "Fonts/arialbd.ttf")))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="Heading")
    return {
        "kicker": ParagraphStyle("kicker", fontName="Heading", fontSize=10, leading=14, textColor=TEAL),
        "title": ParagraphStyle("title", fontName="Heading", fontSize=30, leading=35, textColor=NAVY, spaceAfter=12),
        "h1": ParagraphStyle("h1", fontName="Heading", fontSize=23, leading=28, textColor=NAVY, spaceAfter=10),
        "h2": ParagraphStyle("h2", fontName="Heading", fontSize=13, leading=17, textColor=NAVY, spaceBefore=10, spaceAfter=6),
        "body": ParagraphStyle("body", fontName="Body", fontSize=10, leading=15, textColor=NAVY, spaceAfter=9),
        "note": ParagraphStyle("note", fontName="Body", fontSize=8.5, leading=12, textColor=GRAY, spaceAfter=8),
        "cell": ParagraphStyle("cell", fontName="Body", fontSize=8.3, leading=11, textColor=NAVY),
        "number": ParagraphStyle("number", fontName="Body", fontSize=8.3, leading=11, textColor=NAVY, alignment=TA_RIGHT),
        "header": ParagraphStyle("header", fontName="Heading", fontSize=8.5, leading=11, textColor=colors.white),
    }


def build(story, style):
    records = {(row["metric"], row["design"]): row for row in read_csv("statistics.csv")}
    n = int(records[("mean_wait_min", "Base")]["n"])

    def add(value, kind="body"):
        story.append(Paragraph(value, style[kind]))

    def table(headers, rows, widths, number_columns=()):
        data = [[Paragraph(header, style["header"]) for header in headers]]
        for row in rows:
            data.append([Paragraph(str(cell), style["number" if idx in number_columns else "cell"])
                         for idx, cell in enumerate(row)])
        grid = Table(data, colWidths=widths, hAlign="LEFT", repeatRows=1)
        grid.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
            ("LINEBELOW", (0, -1), (-1, -1), .45, GRID),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.extend([grid, Spacer(1, 9)])

    def mean_for(key, design):
        return float(records[key, design]["mean"])

    def interval(row, kind):
        return f'{float(row[kind + "_low"]):,.2f} to {float(row[kind + "_high"]):,.2f}'

    def result_row(key):
        b, a, d = (records[key, item] for item in ("Base", "Alternative", "Alternative - Base"))
        return (LABELS[key], f'{float(b["mean"]):,.2f}', f'{float(a["mean"]):,.2f}',
                f'{float(d["mean"]):+,.2f}', interval(d, "ci"))

    add("IE3081  /  MODELING AND DISCRETE SIMULATION", "kicker")
    add("Electric vehicle<br/>charging station", "title")
    add("Final project report", "h2")
    add("Mesut Ahmet Travacı  ·  İbrahim Kabadayı  ·  Cihangir Yaman  ·  Kamil Furkan Kunt", "note")
    add(f"We compared two six-charger configurations using {n} paired replications of 72 hours each. "
        "The Alternative reduced mean waiting time from <b>9.60 to 6.14 minutes</b> and increased "
        "completed charges from <b>105.54 to 123.42 EVs per run</b>. The result favors the Alternative "
        "when shorter waits and more completed charges are the priorities.")

    chart = Drawing(WIDTH, 115)
    chart.add(String(0, 102, "Mean wait before charging (minutes)", fontName="Heading", fontSize=10, fillColor=NAVY))
    x0, scale = 89, 30
    for tick in range(0, 13, 2):
        x = x0 + scale * tick
        chart.add(Line(x, 22, x, 88, strokeColor=GRID, strokeWidth=.6))
        chart.add(String(x, 9, str(tick), textAnchor="middle", fontName="Body", fontSize=8, fillColor=GRAY))
    for design, y, fill in (("Base", 66, NAVY), ("Alternative", 34, TEAL)):
        row = records["mean_wait_min", design]
        end = x0 + scale * float(row["mean"])
        chart.add(String(0, y + 2, design, fontName="Body", fontSize=9, fillColor=NAVY))
        chart.add(Rect(x0, y - 3, end - x0, 12, fillColor=fill, strokeColor=None))
        lo, hi = (x0 + scale * float(row["ci_" + side]) for side in ("low", "high"))
        chart.add(Line(lo, y + 3, hi, y + 3, strokeColor=colors.black, strokeWidth=1.2))
        for x in (lo, hi):
            chart.add(Line(x, y - 4, x, y + 10, strokeColor=colors.black, strokeWidth=1.1))
    story.append(chart)
    add("Bars show replication means. Whiskers show 95% confidence intervals.", "note")
    keys = ("mean_wait_min", "served", "renege_pct", "balk_pct", "mean_queue", "energy_delivered_kwh")
    table(("Output", "Base", "Alternative", "Difference", "95% paired CI"), map(result_row, keys),
          (155, 56, 68, 65, WIDTH - 344), (1, 2, 3, 4))
    add("Differences are Alternative minus Base. Rate differences are percentage points.", "note")
    add("The Alternative delivered about 789 kWh more per run and reneging still averaged 77.99%. "
        "The experiment measures energy delivered to batteries. Electricity cost and charging losses were outside the model.")

    story.append(PageBreak())
    add("Station logic and inputs", "h1")
    add("The station starts empty. An arriving EV starts charging immediately when a charger is available. "
        "When all chargers are busy, the EV joins a FIFO queue if space is available, or balks. "
        "A waiting EV reneges when its patience expires. A charger finishing a session takes the "
        "first waiting EV eligible for that charger.")
    diagram = Drawing(WIDTH, 78)
    for x, w, title, caption in ((0, 135, "EV arrival", "Battery, SOC, patience"), (182, 140, "Queue lane", "FIFO and timeout"),
                                  (369, 138, "Charging point", "Seize, charge, release")):
        diagram.add(Rect(x, 21, w, 49, rx=4, ry=4, fillColor=PALE, strokeColor=GRID))
        diagram.add(String(x + 9, 49, title, fontName="Heading", fontSize=11, fillColor=NAVY))
        diagram.add(String(x + 9, 32, caption, fontName="Body", fontSize=8.5, fillColor=GRAY))
    for start, end in ((135, 182), (322, 369)):
        diagram.add(Line(start, 45, end - 5, 45, strokeColor=TEAL, strokeWidth=1.4))
        diagram.add(Line(end - 10, 49, end - 5, 45, strokeColor=TEAL))
        diagram.add(Line(end - 10, 41, end - 5, 45, strokeColor=TEAL))
    story.append(diagram)
    add("Controllable settings", "h2")
    table(("Input", "Base", "Alternative"), (
        ("Charger mix", "4 AC, 2 DC", "2 AC, 4 DC"),
        ("Queue discipline", "One shared FIFO", "Separate AC and DC FIFO lanes"),
        ("Waiting capacity", "10 total spaces", "10 total spaces across both lanes"),
        ("Rated power", "9 kW AC, 15 kW DC", "9 kW AC, 15 kW DC"),
    ), (136, 167, WIDTH - 303))
    add("When both charger types are idle, the vehicle uses its sampled preference. With one available "
        "type, it takes that type. When both types are busy, the Alternative chooses the shorter lane "
        "and breaks ties toward AC. It holds that assignment until service or abandonment. This follows "
        "the earlier alternative-design branch.")
    add("External and stochastic inputs", "h2")
    table(("Input", "Distribution or rule"), (
        ("Station demand", "Expected arrivals per day ~ Triangular(150, 200, 250). Each hour has Poisson arrivals, with twice the weight from 07:00-10:00 and 17:00-20:00. The 24 hourly weights sum to 30."),
        ("EV type and charge limit", "40 / 90 / 120 kWh with probabilities 35% / 45% / 20%. The corresponding EV power limits are 50 / 100 / 150 kW."),
        ("Initial SOC by EV type", "Levels 5% / 40% / 55%. Probability rows are 40/35/25% for 40 kWh, one third each for 90 kWh, and 25/35/40% for 120 kWh."),
        ("Target SOC and patience", "Triangular(80%, 90%, 100%) for target SOC, using the existing model. Triangular(5, 15, 30) minutes for patience."),
        ("Charger preference", "DC preference probability by EV type is 30% / 60% / 85%."),
    ), (136, WIDTH - 136))
    add("EVs carry identity, arrival time, battery and SOC, patience, and power limit. Charger objects "
        "carry type, rated power, and free/busy state. FIFO queues track waiting counts, and the model "
        "integrates those counts and busy charger time between events.", "note")

    story.append(PageBreak())
    add("Experiments and interpretation", "h1")
    add(f"The {n} random seeds produce independent 72-hour demand realizations. Each Base/Alternative "
        "pair reuses the arrival times, EV marks, and preference draws. The paired difference therefore "
        "compares the designs under the same demand. Charging time is 60 × requested kWh divided by "
        "effective kW, with effective power capped by the EV rating.")
    add("Output definitions", "h2")
    add("Wait is arrival to charging start, averaged over EVs that started, including immediate starts. "
        "Balking and reneging both use total station arrivals as the denominator. AC and DC utilization each "
        "divide active charger-minutes by the number of chargers of that type times 4,320 minutes. "
        "Mean queue length is time-weighted across all lanes. Peak queue is the largest combined count. "
        "Delivered energy integrates active charging through the cutoff. Completed-session energy includes "
        "only EVs that finished. Interarrival gaps exclude time before the first and after the last arrival.")
    add("Sensitivity to waiting capacity and DC power", "h2")
    rows = sorted(read_csv("sensitivity.csv"),
                  key=lambda r: (int(r["dc_kw"]), int(r["queue_capacity"]), r["design"] != "Base"))
    table(("Design", "Spaces", "DC kW", "Served", "Wait min", "Balk %", "Renege %"),
          ((r["design"], r["queue_capacity"], r["dc_kw"],
            *(f'{float(r[key]):.2f}' for key in ("served", "mean_wait_min", "balk_pct", "renege_pct"))) for r in rows),
          (111, 60, 65, 67, 68, 66, WIDTH - 437), (1, 2, 3, 4, 5, 6))
    add("Additional waiting spaces mainly switched lost demand from balking to reneging. Raising DC power "
        "to 30 kW increased completed charges in both configurations while holding the queue capacity fixed. "
        "The main comparison changes charger mix and queue structure together.")
    add("Precision and run planning", "h2")
    plan = records["mean_wait_min", "Alternative - Base"]
    add(f"Use Student t intervals across independent runs, or across paired differences for the comparison. "
        f"The estimated replication requirement is <b>{plan['planned_runs']} total runs per design</b>, "
        f"or <b>{plan['additional_runs']} additional matched pairs</b>, for a 10% narrower confidence "
        "half-width on outputs with nonzero sample variance. Zero-variance rows have a zero observed half-width "
        "and no projected increment. The next-run prediction intervals are approximate and can cross physical bounds.")

    for number, subset in enumerate((list(LABELS)[:9], list(LABELS)[9:]), 1):
        story.append(PageBreak())
        add(f"Appendix {number} | Replication outputs", "h1")
        add("Each cell shows the mean, then the 95% confidence interval (CI) and the approximate "
            "95% prediction interval (PI). The last column uses paired Alternative-minus-Base differences.")
        rows = []
        for key in subset:
            row = [LABELS[key]]
            for design in ("Base", "Alternative", "Alternative - Base"):
                value = records[key, design]
                row.append(f'<b>{float(value["mean"]):,.2f}</b><br/>'
                           f'CI {interval(value, "ci")}<br/>PI {interval(value, "pi")}')
            rows.append(row)
        table(("Output", "Base", "Alternative", "Paired difference"), rows,
              (117, 130, 130, WIDTH - 377))
        if number == 1:
            add("CI half-width = t × s / sqrt(n). PI half-width = t × s × sqrt(1 + 1/n). "
                "The run plan finds the smallest new n whose projected CI half-width is at most "
                "90% of the observed half-width, using the pilot standard deviation.", "note")
        else:
            add("Verification and scope", "h2")
            add("The shared Java event core runs inside EVCS_Study.alp and in the batch runner. "
                "The first paired seed was run to hour 72 in AnyLogic 8.9.10 and agreed with the CSV. "
                "Every replication reconciled arrivals with completed, waiting, charging, balked, and reneged EVs.")
            add("EVCS.alp is the road-traffic demonstration. In 2D it shows entry, queuing, parking, and "
                "exit paths. The 3D view adds vehicles and scenery. The analytical study abstracts away road travel "
                "and shows each design's queue and charger metrics side by side. No field observations were supplied "
                "to validate the demand or patience assumptions.")
            add("Sources and project materials", "h2")
            add('IE3081 Homework 4, Project Step 2, Conceptual Model, supplied assignment PDF. '
                'Repository input specifications and '
                '<link href="https://github.com/MesutMG/EVCS/issues">GitHub issues</link> #15-17, #22-26, #28, and #29. '
                'Raw paired replications, sensitivity runs, and complete statistical estimates accompany this report.', "note")


def footer(canvas, doc):
    canvas.setFillColor(GRAY)
    canvas.setFont("Body", 8)
    canvas.setStrokeColor(GRID)
    canvas.line(44, 42, A4[0] - 44, 42)
    canvas.drawString(44, 27, "IE3081  /  Electric vehicle charging station")
    canvas.drawRightString(A4[0] - 44, 27, f"{doc.page}")


if __name__ == "__main__":
    output = ROOT / "output/pdf/EVCS-Final-Report.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)
    story = []
    build(story, styles())
    document = SimpleDocTemplate(str(output), pagesize=A4, leftMargin=44, rightMargin=44,
                                 topMargin=43, bottomMargin=56, title="EV Charging Station - Final Project Report",
                                 author="IE3081 EVCS project group")
    document.build(story, onFirstPage=footer, onLaterPages=footer)
