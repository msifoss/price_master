import os
import sys
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from textwrap import wrap
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

LETTERHEAD = os.getenv("LETTERHEAD")

# Font settings with defaults
FONT_NAME = os.getenv("FONT_NAME", "Times-Roman")
FONT_SIZE = int(os.getenv("FONT_SIZE", "12"))
LINE_HEIGHT = int(os.getenv("LINE_HEIGHT", "16"))

# Margins (inches → points)
LEFT_MARGIN = float(os.getenv("MARGIN_LEFT", "0.5")) * inch
RIGHT_MARGIN = float(os.getenv("MARGIN_RIGHT", "0.5")) * inch
TOP_MARGIN = float(os.getenv("MARGIN_TOP", "0.75")) * inch
BOTTOM_MARGIN = float(os.getenv("MARGIN_BOTTOM", "0.5")) * inch

# Wrap settings
WRAP_CHARS = os.getenv("WRAP_CHARS")
WRAP_CHARS = int(WRAP_CHARS) if WRAP_CHARS and WRAP_CHARS.isdigit() else None

PAGE_WIDTH, PAGE_HEIGHT = LETTER


def draw_letterhead(c):
    """Draw the letterhead image at the very top of the page, return y start for text."""
    if LETTERHEAD and os.path.exists(LETTERHEAD):
        img = ImageReader(LETTERHEAD)
        img_width, img_height = img.getSize()

        # Scale to max page width (within margins)
        max_width = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN
        scale = max_width / img_width
        draw_width = max_width
        draw_height = img_height * scale

        # Position at top
        x = LEFT_MARGIN
        y = PAGE_HEIGHT - TOP_MARGIN - draw_height

        c.drawImage(
            LETTERHEAD,
            x,
            y,
            width=draw_width,
            height=draw_height,
            preserveAspectRatio=True,
            mask="auto",
        )

        # Return starting y below the image
        return y - LINE_HEIGHT
    else:
        return PAGE_HEIGHT - TOP_MARGIN


def write_paragraphs(c, text, start_y):
    """Write wrapped paragraphs into the PDF with configured fonts."""
    y = start_y
    c.setFont(FONT_NAME, FONT_SIZE)

    # Auto-calc wrap width if not set
    if WRAP_CHARS:
        chars_per_line = WRAP_CHARS
    else:
        chars_per_line = int((PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN) / (FONT_SIZE * 0.6))

    paragraphs = text.split("\n")
    for para in paragraphs:
        if not para.strip():
            y -= LINE_HEIGHT
            continue

        wrapped = wrap(para, width=chars_per_line)
        for line in wrapped:
            if y < BOTTOM_MARGIN:
                c.showPage()
                y = draw_letterhead(c)
                c.setFont(FONT_NAME, FONT_SIZE)
            c.drawString(LEFT_MARGIN, y, line)
            y -= LINE_HEIGHT

    return y


def create_pdf(output_file, staples_dir="staples"):
    c = canvas.Canvas(output_file, pagesize=LETTER)

    # Find numbered subfolders
    subfolders = [f for f in os.listdir(staples_dir) if f.isdigit()]
    subfolders.sort(key=lambda x: int(x))

    for subfolder in subfolders:
        folder_path = os.path.join(staples_dir, subfolder)
        txt_files = [f for f in os.listdir(folder_path) if f.endswith(".txt")]
        txt_files.sort()

        for txt_file in txt_files:
            with open(os.path.join(folder_path, txt_file), "r", encoding="utf-8") as f:
                text = f.read().strip()

            if not text:
                continue  # skip empty files

            if c.getPageNumber() > 0:
                c.showPage()

            y_start = draw_letterhead(c)
            write_paragraphs(c, text, y_start)

    c.save()
    print(f"✅ PDF created: {output_file}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python merge_txt_to_pdf.py <output_file.pdf>")
        sys.exit(1)

    output_pdf = sys.argv[1]
    create_pdf(output_pdf)
