"""Makes the sample policy PDF and the matching page text.

Everything here is invented. Run: python samples/make_policy.py
"""
import json
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

HERE = Path(__file__).parent
NOTE = "SAMPLE DOCUMENT. Sample Life Insurance is not a real company. This is not a real policy."
WIDTH, HEIGHT = A4


def as_html(rows):
    return "<table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows) + "</table>"


def record_place(flowable, block):
    """Note where a paragraph or table is drawn, as Document AI would report it."""
    draw = flowable.drawOn

    def draw_on(canvas, x, y, *args, **options):
        if isinstance(flowable, Table):
            w, h = flowable._width, flowable._height
        else:
            w, h = flowable.width, flowable.height
        block["box"] = [round(n, 4) for n in (x / WIDTH, 1 - (y + h) / HEIGHT, (x + w) / WIDTH, 1 - y / HEIGHT)]
        return draw(canvas, x, y, *args, **options)

    flowable.drawOn = draw_on


PAGES = [
    ("Your policy at a glance", [
        "Dear Policyholder, thank you for choosing the Sample Secure Savings Plan, a participating life insurance savings policy.",
        "Free-look period: You may return this policy within 30 days of receiving it if you disagree with any of its terms. We will refund the premium paid after deducting the proportionate risk premium, medical examination costs and stamp duty.",
        "Please read every page. If anything differs from what you were told, contact us in writing.",
    ]),
    ("Policy schedule", [
        [["Item", "Details"], ["Plan", "Sample Secure Savings Plan"], ["Policy term", "20 years"], ["Premium payment term", "10 years"], ["Premium frequency", "Yearly"], ["Premium instalment (without tax)", "Rs. 1,00,000"], ["Sum assured on death", "Rs. 10,00,000"]],
        "The premium of Rs. 1,00,000 is payable yearly, at the start of each policy year, for the full premium payment term of 10 years.",
        "The policy term is 20 years from the date the risk starts.",
    ]),
    ("Benefits", [
        "Death benefit: If the life assured dies during the policy term while the policy is in force, we will pay the sum assured on death of Rs. 10,00,000 plus any bonuses declared.",
        "Maturity benefit: If the life assured is alive at the end of the policy term and all premiums have been paid, we will pay the guaranteed maturity benefit of Rs. 12,00,000 plus any bonuses declared.",
        "Bonuses are not guaranteed. They depend on the future performance of the participating fund.",
        "No benefit is payable to a living policyholder before the end of the policy term, except the surrender value.",
    ]),
    ("Benefit illustration", [
        "This illustration assumes that all premiums are paid on time.",
        "The illustrated maturity amount of Rs. 20,00,000 includes bonuses of Rs. 8,00,000 that are not guaranteed.",
        "Actual amounts may be lower or higher than shown.",
    ]),
    ("Stopping early", [
        "If you stop paying during the first policy year, the policy lapses and nothing is payable.",
        "If you surrender the policy after paying two full years of premiums, the surrender value is 30% of the total premiums paid.",
        "The surrender value rises each year, as set out in the table we will send on request.",
    ]),
    ("General terms", [
        "Nomination: You may name a person to receive the death benefit.",
        "Grievances: Write to the Grievance Officer at the address on your policy schedule. If you are not satisfied, you may approach the Insurance Ombudsman.",
        "This document is the entire contract. No agent may change its terms.",
    ]),
]


def main():
    styles = getSampleStyleSheet()
    story, pages = [], []
    for number, (title, items) in enumerate(PAGES, 1):
        blocks = []

        def add(flowable, text, gap, blocks=blocks):
            blocks.append({"text": text, "box": None})
            record_place(flowable, blocks[-1])
            story.extend([flowable, Spacer(1, gap)])

        add(Paragraph(NOTE, styles["Italic"]), NOTE, 16)
        add(Paragraph(title, styles["Heading1"]), title, 1)
        for item in items:
            if isinstance(item, list):
                add(Table(item, style=[("GRID", (0, 0), (-1, -1), 0.5, "grey")], hAlign="LEFT"), as_html(item), 10)
            else:
                add(Paragraph(item, styles["BodyText"]), item, 10)
        if number < len(PAGES):
            story.append(PageBreak())
        pages.append({"page": number, "ok": True, "blocks": blocks})
    SimpleDocTemplate(str(HERE / "policy.pdf"), pagesize=A4, title="Sample policy (not real)", invariant=1).build(story)
    (HERE / "policy_pages.json").write_text(json.dumps(pages, ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    main()
