"""One PDF to send to the insurer: what was said and when, the clause, the letter, and the policy pages with the clauses marked.

It is made when the visitor asks for it, from the policy in the request, and it is not stored.
"""
import io
import re
import threading
from datetime import date
from pathlib import Path

from fpdf import FPDF
from pypdf import PdfReader, PdfWriter

from .letters import money_lines, OWN, title_of
from .text import written_in
from .wording import clock, rupees

FONTS = Path(__file__).parent / "fonts"
INK, SOFT, RED, GREEN = (26, 28, 32), (85, 90, 99), (176, 42, 42), (44, 98, 72)


class _Paper(FPDF):
    def __init__(self, notice=""):
        super().__init__(format="A4")
        self.notice, self.trial, self.widths, self.wrapped = notice, False, {}, {}
        self.set_margins(20, 18)
        self.c_margin = 0
        self.set_auto_page_break(True, 20)
        self.add_font("latin", "", FONTS / "telugu.ttf")  # Anek Telugu also holds the Latin letters
        self.add_font("latin", "B", FONTS / "bold.ttf")
        self.set_text_shaping(True)

    def header(self):
        if self.notice:
            self.set_font("latin", "B", 10)
            self.set_text_color(*RED)
            self.cell(0, 6, self.notice, align="C", new_x="LMARGIN", new_y="NEXT")
            self.ln(3)

    def together(self, write):
        """Start a new page only if this part does not fit on the rest of this one."""
        before, self.trial = self.y, True
        write(self)
        end, self.y, self.trial = self.y, before, False
        if end > self.page_break_trigger:
            self.add_page()
        write(self)

    def rule(self):
        """A thin line across the page."""
        if not self.trial:
            self.set_draw_color(205, 208, 213)
            self.line(20, self.y, 190, self.y)
        self.ln(3)

    def footer(self):
        self.set_y(-14)
        self.set_font("latin", size=8)
        self.set_text_color(*SOFT)
        self.cell(0, 6, f"Made with Said vs Signed · page {self.page_no()}", align="C")

    def _wide(self, font, size, part):
        key = font, size, part
        if key not in self.widths:
            self.set_font(*font, size)
            self.widths[key] = self.get_string_width(part)
        return self.widths[key]

    def _wrapped(self, text, size, bold):
        """The lines of the text. Each is a list of [font, letters, width]: the script in its own font, the rest in the other."""
        script = written_in(text)
        own = script if script and script != "Telugu" else None  # the Latin font also holds Telugu
        if own and own.lower() not in self.fonts:
            self.add_font(own, "", FONTS / f"{own.lower()}.ttf")
        plain = ("latin", "B" if bold and not script else "")
        lines, used, space = [[]], 0, self._wide(plain, size, " ")
        for word in text.split():
            pieces = []
            for part in re.findall(r"[\u0900-\u0d7f\u200c\u200d]+|[^\u0900-\u0d7f\u200c\u200d]+", word):
                font = (own, "") if own and re.match(r"[\u0900-\u0d7f\u200c\u200d]", part) else plain
                pieces.append([font, part, self._wide(font, size, part)])
            wide = sum(x[2] for x in pieces)
            if used and used + space + wide > self.epw:
                lines.append([])
                used = 0
            if used:
                pieces.insert(0, [plain, " ", space])
                used += space
            used += wide
            for font, part, width in pieces:
                if lines[-1] and lines[-1][-1][0] == font:  # fewer, longer pieces are much faster to draw
                    lines[-1][-1][1] += part
                    lines[-1][-1][2] += width
                else:
                    lines[-1].append([font, part, width])
        return lines

    def write_line(self, text, size=10.5, bold=False, color=INK, gap=1.5):
        """Wraps and draws the text ourselves. With its fallback fonts, fpdf2 sometimes forgot the font at the start of a new line."""
        key = text, size, bold
        if key not in self.wrapped:
            self.wrapped[key] = self._wrapped(text, size, bold)
        height = size * 0.52
        for line in self.wrapped[key]:
            if not self.trial:
                if self.y + height > self.page_break_trigger:
                    self.add_page()
                self.set_text_color(*color)
                for font, part, width in line:
                    self.set_font(*font, size)
                    self.cell(width, height, part)
            self.ln(height)
        self.ln(gap)


def _write_finding(paper, number, finding, recording, color):
    promise, clause = finding["promise"], finding["clause"]
    paper.rule()
    paper.write_line(f"{number}. {finding['headline']['en']}", 12.5, bold=True, color=color)
    at = f", at {clock(promise['start'])} in the recording" if recording and promise.get("start") is not None else ""
    paper.write_line(f"Said{at}", 9, color=SOFT, gap=0.5)
    paper.write_line(promise["quote"], 12)
    if promise["english"] != promise["quote"]:
        paper.write_line(f"In English: {promise['english']}", 10, color=SOFT)
    if clause:
        # A clause under a doubt is only the nearest one, so it does not count as what was signed about this.
        place = "The nearest clause" if finding["verdict"] == "not_sure" else "Signed"
        paper.write_line(f"{place}, page {clause['page']} of the policy", 9, color=SOFT, gap=0.5)
        paper.write_line(clause["quote"], 11, gap=4)
    else:
        paper.write_line("Signed", 9, color=SOFT, gap=0.5)
        paper.write_line("We could not find a clear clause for this." if finding["verdict"] == "not_sure"
                         else "We searched every page of the policy and could not find this.", 11, gap=4)


def _write_money(paper, returned):
    paper.write_line("The money", 14, bold=True)
    years = returned["term_years"]
    paper.write_line(f"Premiums in all: {rupees(returned['total_paid'])}.", gap=0.5)
    for kind, words in (("guaranteed", "Guaranteed"), ("projected", "Not guaranteed, only if bonuses are paid:")):
        if kind in returned:
            x = returned[kind]
            paper.write_line(f"{words} {rupees(x['amount'])} after {years} years (page {x['page']}). That is about {x['yearly_return']}% a year.", gap=0.5)
    paper.write_line("Before tax, and without a value for the life cover.", 9, color=SOFT)


def _numbered(result: dict) -> list[tuple[int, dict]]:
    """What does not match comes first, then doubts, then what matches. The same numbers stand beside the marks on the policy pages."""
    order = {"differs": 0, "missing": 0, "not_sure": 1, "agrees": 2}
    return list(enumerate(sorted(result["findings"], key=lambda f: order[f["verdict"]]), 1))


def _own_pages(paper, result, language, translated):
    """The same result in the buyer's language. The English pages are for the company."""
    say = OWN[language]
    recording = result["source"] == "recording"
    paper.write_line(say["title"], 18, bold=True, gap=1.5)
    paper.write_line(say["note"], 10.5, color=SOFT, gap=4)
    for number, finding in _numbered(result):
        promise, clause = finding["promise"], finding["clause"]
        color = {"agrees": GREEN, "not_sure": INK}.get(finding["verdict"], RED)

        def write(on, number=number, finding=finding, promise=promise, clause=clause, color=color):
            on.rule()
            on.write_line(f"{number}. {title_of(finding, language)}", 12.5, bold=True, color=color)
            at = f" ({clock(promise['start'])})" if recording and promise.get("start") is not None else ""
            on.write_line(f"{say['said']}{at}", 9, color=SOFT, gap=0.5)
            on.write_line(translated.get(promise["quote"], promise["quote"]), 11.5)
            if clause:
                on.write_line(f"{say['signed']} ({say['page'].format(n=clause['page'])})", 9, color=SOFT, gap=0.5)
                on.write_line(translated.get(clause["quote"], clause["quote"]), 11, gap=4)
        paper.together(write)
    if result["returns"]:
        paper.together(lambda on: [on.write_line(line, 11, gap=0.5) for line in money_lines(result["returns"], language)])


def _pages(result: dict, letter: str, today: date, language: str, translated: dict) -> bytes:
    paper = _Paper("DEMONSTRATION ONLY. The sale and the policy are made up." if result.get("prepared") else "")
    paper.set_title("What was said and what was signed")
    if language in OWN:
        paper.add_page()
        _own_pages(paper, result, language, translated)
    paper.add_page()
    paper.write_line("What was said and what was signed", 19, bold=True, gap=2)
    recording = result["source"] == "recording"
    source = "a recording of the sale. Times are minutes and seconds from its start" if recording else "what the buyer remembers"
    paper.write_line(f"{today:%d %B %Y}. The promises come from {source}. The clauses are quoted from the policy, and the pages are attached "
                     "with each clause marked. English translations were made by AI. Please check them before you send this.", 9.5, color=SOFT, gap=4)
    if result["pages_read"] < result["pages_total"]:
        paper.write_line(f"This check is not complete. Only {result['pages_read']} of {result['pages_total']} pages of the policy could be read.",
                         11, bold=True, color=RED, gap=4)
    findings = _numbered(result)
    for title, verdicts, color in (("Promises that do not match", ("differs", "missing"), RED), ("Not clear from the policy", ("not_sure",), INK),
                                   ("Promises that match", ("agrees",), GREEN)):
        part = [(number, f) for number, f in findings if f["verdict"] in verdicts]
        for place, (number, finding) in enumerate(part):
            def write(on, title=title if place == 0 else "", number=number, finding=finding, color=color):
                if title:
                    on.write_line(title, 14, bold=True, gap=2)
                _write_finding(on, number, finding, recording, color)
            paper.together(write)
    if result["returns"]:
        paper.together(lambda on: _write_money(on, result["returns"]))
    if letter.strip():
        paper.add_page()
        for paragraph in letter.strip().split("\n"):
            paper.write_line(paragraph, 10.5, gap=0) if paragraph.strip() else paper.ln(3)
    return bytes(paper.output())


def _marks(size: tuple[float, float], found: list[tuple[int, list[float], tuple]]) -> bytes:
    """A clear page of the same size, with a box and a number for each clause."""
    width, height = size
    sheet = FPDF(unit="pt", format=(width, height))
    sheet.set_auto_page_break(False)
    sheet.add_page()
    sheet.set_line_width(1.5)
    sheet.set_font("helvetica", "B", 12)
    used = {}
    for number, (x1, y1, x2, y2), color in found:
        sheet.set_draw_color(*color)
        sheet.set_text_color(*color)
        beside = used[x1, y1] = used.get((x1, y1), -1) + 1  # two promises can meet the same clause
        sheet.rect(x1 * width - 3, y1 * height - 3, (x2 - x1) * width + 6, (y2 - y1) * height + 6)
        sheet.text(max(4, x1 * width - 18), y1 * height + 10 + 14 * beside, str(number))
    return bytes(sheet.output())


_one_at_a_time = threading.Lock()  # on a small server, several at once would all be slow


def make(result: dict, policy: bytes, letter: str, today: date, language: str = "en", translated: dict | None = None) -> bytes:
    with _one_at_a_time:
        return _make(result, policy, letter, today, language, translated or {})


def _make(result, policy, letter, today, language, translated):
    book = PdfWriter()
    book.append(io.BytesIO(_pages(result, letter, today, language, translated)))
    marked = {}
    for number, finding in _numbered(result):
        if finding["clause"] and finding["clause"]["box"]:
            color = {"agrees": GREEN, "not_sure": SOFT}.get(finding["verdict"], RED)
            marked.setdefault(finding["clause"]["page"], []).append((number, finding["clause"]["box"], color))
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
