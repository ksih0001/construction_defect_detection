"""Printable inspection reports. Images are read one at a time."""
from datetime import datetime
from io import BytesIO
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from detector import COLORS

# Register a font that can render the operator's name when it is not ASCII.
for path in ("C:/Windows/Fonts/simhei.ttf",
             "/System/Library/Fonts/PingFang.ttc",
             "/System/Library/Fonts/STHeiti Light.ttc"):
    if Path(path).exists():
        try:
            pdfmetrics.registerFont(TTFont("SiteText", path, subfontIndex=0))
            break
        except Exception:
            continue
else:
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

NAVY, MUTED, TEAL = "#152f40", "#516878", "#006d68"
MARK = Path(__file__).resolve().parent / "web" / "detecta-mark-white.png"
REASONS = {
    "small": "Skipped - image too small",
    "blur": "Skipped - insufficient sharpness or texture",
    "invalid": "Skipped - invalid or unsupported image",
    "error": "Analysis failed - retry this image",
}
MODE_TEXT = {
    "rules": "Experimental rules  /  Scores are not probabilities",
    "hybrid": "Crack: YOLO26 model  /  Spalling & corrosion: experimental rules",
}


def _score_text(finding, mode):
    if finding.get("source") == "model":
        return f"{finding['score']:.1%}  (model)"
    if mode == "rules":
        return f"{finding['score']:.2f}"
    return f"{finding['score']:.2f}  (rule)"


def make_report(db, job, user, output):
    canvas = Canvas(output, pagesize=A4, pageCompression=1)
    canvas.setTitle("Inspection " + job["id"][:8])
    mode = job.get("mode", "rules")
    date = datetime.fromtimestamp(job["created"]).strftime("%d %b %Y   %H:%M")

    def box(x, y, width, height, color):
        canvas.setFillColor(HexColor(color))
        canvas.rect(x, y, width, height, fill=1, stroke=0)

    def text(x, y, value, size=10, color=NAVY, bold=False, width=510):
        value = str(value)
        font = ("Helvetica-Bold" if bold else "Helvetica") if value.isascii() else "SiteText"
        while len(value) > 3 and pdfmetrics.stringWidth(value, font, size) > width:
            value = value[:-4] + "..."
        canvas.setFont(font, size)
        canvas.setFillColor(HexColor(color))
        canvas.drawString(x, y, value)

    def header():
        box(0, 760, A4[0], 82, NAVY)
        canvas.drawImage(str(MARK), 38, 781, width=34, height=34, mask="auto")
        text(82, 796, "Detecta    /    Surface inspection", 16, "#ffffff", True)
        text(436, 797, "REF   " + job["id"][:8].upper(), 10, "#bfe4e6", True)
        text(40, 733, date, 10, MUTED)
        text(230, 733, user, 10, MUTED, width=321)
        if mode in MODE_TEXT:  # only the fallback modes are labelled
            text(40, 711, MODE_TEXT[mode], 10, TEAL, True)

    def footer():
        box(40, 78, 515, 1, "#c1d2d9")
        text(40, 59, "Candidate regions only. An inspector must verify each photo, "
                      "including unmarked areas.", 10, MUTED)
        text(40, 41, "Box sizes are in original pixels. No physical dimensions or safety assessment.",
             9, MUTED)
        text(530, 41, str(canvas.getPageNumber()), 10, NAVY, True)
        canvas.showPage()

    for index, photo in enumerate(job["photos"], 1):
        header()
        text(40, 674, f"Photo {index:03} / {job['total']:03}", 19, NAVY, True)
        text(245, 676, f"{job['skipped']} skipped in batch   |   "
                       f"{job['size'] / 1048576:.2f} MB", 10, MUTED)
        text(40, 649, photo["name"], 12)
        text(40, 626, f"Image size   {photo['width']} x {photo['height']} px", 10, MUTED)
        blob = db.execute("SELECT preview FROM photos WHERE job=? AND id=?",
                          (job["id"], photo["id"])).fetchone()[0]
        box(40, 305, 515, 304, "#eff4f7")
        if blob:
            canvas.drawImage(ImageReader(BytesIO(blob)), 40, 305, width=515, height=304,
                             preserveAspectRatio=True)
        else:
            text(64, 450, "No preview available", 12, MUTED)
        findings = photo["findings"]
        if not findings:
            text(40, 262, REASONS.get(photo["status"],
                                      "No candidates flagged. Review the image manually."),
                 12, NAVY, True)
        for number, finding in enumerate(findings):
            if number == 6 or (number > 6 and (number - 6) % 22 == 0):
                footer()
                header()
                text(40, 664, f"Photo {index:03}   /   Continued", 15, NAVY, True)
            if number == 0 or (number >= 6 and (number - 6) % 22 == 0):
                y = 269 if number == 0 else 620
                box(40, y - 9, 515, 28, "#e4eef1")
                for xx, name in zip([50, 208, 312, 444],
                                    ["Candidate", "Confidence / score", "Width x height", "Left, top"]):
                    text(xx, y, name, 10, NAVY, True)
            y -= 23
            x1, y1, x2, y2 = finding["box"]
            text(50, y, f"{number + 1}.  {finding['label']}", 10,
                 COLORS[finding["label"]], True)
            text(208, y, _score_text(finding, mode))
            text(312, y, f"{x2 - x1} x {y2 - y1} px")
            text(444, y, f"{x1}, {y1} px")
        footer()
    canvas.save()
