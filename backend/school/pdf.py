"""The look that receipts, fee statements and report cards share."""

from io import BytesIO
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import BaseDocTemplate, Flowable, Frame, PageTemplate, Paragraph, Table, TableStyle

NAVY = colors.HexColor("#123f94")
BLUE = colors.HexColor("#1d63e0")
PALE = colors.HexColor("#eef4fe")
GOLD = colors.HexColor("#e9a320")
LINE = colors.HexColor("#cdd6e6")
MUTED = colors.HexColor("#55617a")
GREEN = colors.HexColor("#14733f")
RED = colors.HexColor("#b3213a")

body = ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=12.5)
bold = ParagraphStyle("bold", parent=body, fontName="Helvetica-Bold")
right = ParagraphStyle("right", parent=body, alignment=TA_RIGHT)
right_bold = ParagraphStyle("right_bold", parent=bold, alignment=TA_RIGHT)
middle = ParagraphStyle("middle", parent=body, alignment=TA_CENTER)
middle_bold = ParagraphStyle("middle_bold", parent=bold, alignment=TA_CENTER)
small = ParagraphStyle("small", parent=body, fontSize=8, leading=10.5, textColor=MUTED)
small_middle = ParagraphStyle("small_middle", parent=small, alignment=TA_CENTER)
white = ParagraphStyle("white", parent=bold, fontSize=9, leading=11.5, textColor=colors.white)
white_right = ParagraphStyle("white_right", parent=white, alignment=TA_RIGHT)
white_middle = ParagraphStyle("white_middle", parent=white, alignment=TA_CENTER)
heading = ParagraphStyle(
    "heading", parent=bold, fontSize=10.5, leading=14, textColor=NAVY, spaceBefore=9, spaceAfter=4
)


def text(value, style=body):
    return Paragraph(escape(str(value)), style)  # escape: names and comments are plain text


def day(when):
    """A date, or a moment in Kenyan time, as 25 Dec 2026."""
    return (timezone.localtime(when) if hasattr(when, "hour") else when).strftime("%d %b %Y")


class Badge(Flowable):
    """The school's logo. Without one, a circle with the school's initials."""

    def __init__(self, school, size):
        super().__init__()
        self.width = self.height = self.size = size
        self.initials = "".join(w[0] for w in school.name.split() if w[0].isalnum())[:3].upper()
        self.image = None
        if school.logo:
            try:
                with school.logo.open("rb") as file:
                    self.image = ImageReader(BytesIO(file.read()))
            except OSError:
                pass  # a missing file must not stop a receipt

    def draw(self):
        c, half = self.canv, self.size / 2
        if self.image:
            c.drawImage(
                self.image, 0, 0, self.size, self.size, preserveAspectRatio=True, mask="auto"
            )
            return
        c.setFillColor(NAVY)
        c.circle(half, half, half, stroke=0, fill=1)
        c.setStrokeColor(GOLD)
        c.setLineWidth(1.2)
        c.circle(half, half, half - 2.5, stroke=1, fill=0)
        c.setFillColor(colors.white)
        points = self.size * 0.34
        c.setFont("Helvetica-Bold", points)
        c.drawCentredString(half, half - points * 0.36, self.initials)


def shorten(canvas, words, space):
    """Cuts a long line so that it never runs into what stands next to it."""
    if canvas.stringWidth(words) <= space:
        return words
    while words and canvas.stringWidth(f"{words}...") > space:
        words = words[:-1]
    return f"{words.rstrip()}..."


class PageMarks(Flowable):
    """Says what the pages from here on show at the bottom, and across the middle."""

    def __init__(self, footer, stamp=""):
        super().__init__()
        self.footer, self.stamp = footer, stamp

    def wrap(self, *_):
        return 0, 0

    def draw(self):
        self.canv.school_marks = self.footer, self.stamp


def letterhead(school, title, note, width):
    """Logo, name and contacts, then a blue bar with the document's title."""
    size = 19 * mm
    big = ParagraphStyle(
        "big", parent=bold, textColor=NAVY,
        fontSize=17 if len(school.name) < 34 else 13, leading=20 if len(school.name) < 34 else 16,
    )
    words = [text(school.name, big)]
    if school.motto:
        words.append(text(school.motto, ParagraphStyle(
            "motto", parent=body, fontName="Helvetica-Oblique", textColor=MUTED)))
    if school.address:
        words.append(text(school.address, small))
    contacts = "\xa0\xa0|\xa0 ".join(
        f"{label}: {value}" for label, value in (("Tel", school.phone), ("Email", school.email)) if value)
    if contacts:
        words.append(text(contacts, small))
    top = Table([[Badge(school, size), words]], colWidths=[size + 5 * mm, None])
    top.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    name = ParagraphStyle("bar", parent=white, fontSize=11.5, leading=15)
    bar = Table(
        [[text(title, name), text(note, white_right)]], colWidths=[width * 0.55, width * 0.45]
    )
    bar.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY), ("LINEBELOW", (0, 0), (-1, -1), 2, GOLD),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return [top, bar]


def facts(pairs, width, columns=2):
    """Labels with their values, side by side: Name  Amina    Class  Grade 5 East."""
    pairs = [(a, "–" if b in (None, "") else b) for a, b in pairs]
    pairs += [("", "")] * (-len(pairs) % columns)
    rows = [
        [cell for a, b in pairs[i:i + columns] for cell in (text(a, small), text(b, bold))]
        for i in range(0, len(pairs), columns)
    ]
    one = width / columns
    table = Table(rows, colWidths=[one * 0.34, one * 0.66] * columns)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PALE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -2), 0.6, colors.white),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]))
    return table


def tiles(items, width):
    """A row of boxes with a big value each. Items are (label, value) or (label, value, color)."""
    def look(color):
        return ParagraphStyle(
            "tile", parent=middle_bold, fontSize=12 if len(items) < 6 else 11, leading=15,
            textColor=color)

    table = Table(
        [
            [text(label, small_middle) for label, *_ in items],
            [text(value, look(color[0] if color else NAVY)) for _, value, *color in items],
        ],
        colWidths=[width / len(items)] * len(items), splitByRow=0,
    )
    table.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, LINE), ("LINEAFTER", (0, 0), (-2, -1), 0.6, LINE),
        ("TOPPADDING", (0, 0), (-1, 0), 5), ("BOTTOMPADDING", (0, 0), (-1, 0), 0),
        ("TOPPADDING", (0, 1), (-1, 1), 1), ("BOTTOMPADDING", (0, 1), (-1, 1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
    ]))
    return table


def grid(rows, widths, last_is_total=False, tight=False):
    """A table with a blue heading row, and soft stripes so the eye can follow a line."""
    table = Table(rows, colWidths=widths, repeatRows=1)
    look = [
        ("BACKGROUND", (0, 0), (-1, 0), BLUE), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafd")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 1 if tight else 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2 if tight else 4),
    ]
    if last_is_total:
        look += [("BACKGROUND", (0, -1), (-1, -1), PALE), ("LINEABOVE", (0, -1), (-1, -1), 1, BLUE)]
    table.setStyle(TableStyle(look))
    return table


def signatures(labels, width):
    """Lines to sign on, side by side."""
    gap = 8 * mm
    one = (width - gap * (len(labels) - 1)) / len(labels)
    widths, row, look = [], [], [
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]
    for i, label in enumerate(labels):
        if i:
            widths.append(gap)
            row.append("")
        look.append(("LINEABOVE", (len(row), 0), (len(row), 0), 0.7, MUTED))
        widths.append(one)
        row.append(text(label, small))
    table = Table([row], colWidths=widths)
    table.setStyle(TableStyle(look))
    return table


def build(story, size, title, school, margin=14 * mm, pages=False):
    """Turns the pieces into a PDF. With pages=True the bottom says Page 1 of 3."""
    def draw(total):
        def finish(canvas, page):
            footer, stamp = getattr(canvas, "school_marks", ("", ""))
            width, height = size
            canvas.saveState()
            if stamp:
                canvas.setFillColor(RED, alpha=0.13)
                canvas.translate(width / 2, height / 2)
                canvas.rotate(40)
                points = min(90, 1.25 * width / len(stamp))
                canvas.setFont("Helvetica-Bold", points)
                canvas.drawCentredString(0, -points / 3, stamp)
                canvas.restoreState()
                canvas.saveState()
            canvas.setStrokeColor(LINE)
            canvas.setLineWidth(0.6)
            canvas.line(margin, 11 * mm, width - margin, 11 * mm)
            canvas.setFillColor(MUTED)
            canvas.setFont("Helvetica", 7)
            printed = f"Printed {day(timezone.now())}"
            if pages:
                printed += f"   Page {page.page} of {total}"
            canvas.drawRightString(width - margin, 7.5 * mm, printed)
            space = width - 2 * margin - canvas.stringWidth(printed) - 10
            canvas.drawString(margin, 7.5 * mm, shorten(canvas, footer, space))
            canvas.restoreState()

        file = BytesIO()
        document = BaseDocTemplate(
            file, pagesize=size, title=title, author=school.name,
            leftMargin=margin, rightMargin=margin, topMargin=11 * mm, bottomMargin=14 * mm,
        )
        frame = Frame(
            margin, 14 * mm, size[0] - 2 * margin, size[1] - 25 * mm,
            leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
        )
        document.addPageTemplates(PageTemplate(frames=[frame], onPageEnd=finish))
        document.build(story())
        return file.getvalue(), document.page

    # The number of pages is known only after drawing them, so count first.
    file, total = draw(1)
    return draw(total)[0] if pages and total > 1 else file
