"""One PDF to send to the insurer: what was said and when, the clause, the letter, and the policy pages with the clauses marked.

It is made when the visitor asks for it, from the policy in the request, and it is not stored.
"""
import io
from datetime import date
from pathlib import Path

from fpdf import FPDF
from pypdf import PdfReader, PdfWriter

from .text import written_in
from .wording import clock, rupees

FONTS = Path(__file__).parent / "fonts"
INK, SOFT, RED = (20, 48, 43), (75, 99, 93), (168, 31, 40)


class _Paper(FPDF):
    def __init__(self):
        super().__init__(format="A4")
        self.set_margins(20, 18)
        self.set_auto_page_break(True, 20)
        self.add_font("latin", "", FONTS / "telugu.ttf")  # Anek Telugu also holds the Latin letters
        self.add_font("latin", "B", FONTS / "bold.ttf")
        self.set_text_shaping(True)

    def footer(self):
        self.set_y(-14)
        self.set_font("latin", size=8)
        self.set_text_color(*SOFT)
        self.cell(0, 6, f"Made with Said vs Signed · page {self.page_no()}", align="C")

    def write_line(self, text, size=10.5, bold=False, color=INK, gap=1.5):
        script = written_in(text)
        if script and script != "Telugu":
            if script.lower() not in self.fonts:
                self.add_font(script, "", FONTS / f"{script.lower()}.ttf")
            self.set_fallback_fonts(["latin"], exact_match=False)
            self.set_font(script, size=size)
        else:
            self.set_font("latin", "B" if bold and not script else "", size)
        self.set_text_color(*color)
        self.multi_cell(0, size * 0.52, text, align="L", new_x="LMARGIN", new_y="NEXT")
        self.ln(gap)


def _pages(result: dict, letter: str, today: date) -> bytes:
    paper = _Paper()
    paper.set_title("What was said and what was signed")
    paper.add_page()
    paper.write_line("What was said and what was signed", 19, bold=True, gap=2)
    recording = result["source"] == "recording"
    source = "a recording of the sale. Times are minutes and seconds from its start" if recording else "what the buyer remembers"
    paper.write_line(f"{today:%d %B %Y}. The promises come from {source}. The clauses are quoted from the policy, and the pages are attached "
                     "with each clause marked. English translations were made by AI. Please check them before you send this.", 9.5, color=SOFT, gap=5)
    problems = [f for f in result["findings"] if f["verdict"] in ("differs", "missing")]
    for number, finding in enumerate(problems, 1):
        promise, clause = finding["promise"], finding["clause"]
        if paper.will_page_break(55):
            paper.add_page()
        paper.set_draw_color(195, 208, 203)
        paper.line(20, paper.get_y(), 190, paper.get_y())
        paper.ln(3)
        paper.write_line(f"{number}. {finding['headline']['en']}", 12.5, bold=True, color=RED)
        at = f", at {clock(promise['start'])} in the recording" if recording and promise.get("start") is not None else ""
        paper.write_line(f"Said{at}", 9, color=SOFT, gap=0.5)
        paper.write_line(promise["quote"], 12)
        if promise["english"] != promise["quote"]:
            paper.write_line(f"In English: {promise['english']}", 10, color=SOFT)
        if clause:
            paper.write_line(f"Signed, page {clause['page']} of the policy", 9, color=SOFT, gap=0.5)
            paper.write_line(clause["quote"], 11, gap=5)
        else:
            paper.write_line("Signed", 9, color=SOFT, gap=0.5)
            paper.write_line(f"We could not find this in the policy. All {result['pages_total']} pages were searched.", 11, gap=5)
    returned = (result["returns"] or {}).get("guaranteed")
    if returned:
        if paper.will_page_break(25):
            paper.add_page()
        paper.write_line("The money", 12.5, bold=True)
        paper.write_line(f"Premiums in all: {rupees(result['returns']['total_paid'])}. Guaranteed after {result['returns']['term_years']} years: "
                         f"{rupees(returned['amount'])}. That is about {returned['yearly_return']}% a year, before tax and without a value for the life cover.")
    if letter.strip():
        paper.add_page()
        for paragraph in letter.strip().split("\n"):
            paper.write_line(paragraph, 10.5, gap=0) if paragraph.strip() else paper.ln(3)
    return bytes(paper.output())


def _marks(size: tuple[float, float], found: list[tuple[int, list[float]]]) -> bytes:
    """A clear page of the same size, with a box and a number for each clause."""
    width, height = size
    sheet = FPDF(unit="pt", format=(width, height))
    sheet.set_auto_page_break(False)
    sheet.add_page()
    sheet.set_draw_color(*RED)
    sheet.set_text_color(*RED)
    sheet.set_line_width(1.5)
    sheet.set_font("helvetica", "B", 12)
    for number, (x1, y1, x2, y2) in found:
        sheet.rect(x1 * width - 3, y1 * height - 3, (x2 - x1) * width + 6, (y2 - y1) * height + 6)
        sheet.text(max(4, x1 * width - 18), y1 * height + 10, str(number))
    return bytes(sheet.output())


def make(result: dict, policy: bytes, letter: str, today: date) -> bytes:
    book = PdfWriter()
    book.append(io.BytesIO(_pages(result, letter, today)))
    marked = {}
    problems = [f for f in result["findings"] if f["verdict"] in ("differs", "missing")]
    for number, finding in enumerate(problems, 1):
        if finding["clause"] and finding["clause"]["box"]:
            marked.setdefault(finding["clause"]["page"], []).append((number, finding["clause"]["box"]))
    pages = PdfReader(io.BytesIO(policy)).pages
    for number, found in sorted(marked.items()):
        if number > len(pages):
            continue
        page = book.add_page(pages[number - 1])
        page.transfer_rotation_to_content()
        box = page.cropbox
        overlay = PdfReader(io.BytesIO(_marks((float(box.width), float(box.height)), found))).pages[0]
        page.merge_translated_page(overlay, float(box.left), float(box.bottom))
    out = io.BytesIO()
    book.write(out)
    return out.getvalue()
