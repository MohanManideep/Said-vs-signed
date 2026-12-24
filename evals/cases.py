"""Made-up sales talks with the verdict a careful person would give.

expect maps a line to the verdicts we accept. Lines without a promise are left out.
"""
import copy

from app import samples


def lines(*texts):
    return [{"id": f"L{i}", "speaker": "agent", "start": i * 5.0, "end": i * 5.0 + 4, "text": t} for i, t in enumerate(texts, 1)]


def with_loan_clause():
    pages = copy.deepcopy(samples.pages())
    pages[5]["blocks"].append({
        "text": "Policy loan: After two full years of premiums, you may borrow up to 80% of the surrender value. We charge interest of 9% a year on the loan.",
        "box": None,
    })
    return pages


CASES = [
    {
        "name": "sample sale",
        "source": "recording",
        "lines": samples.conversation(),
        "pages": samples.pages(),
        "expect": {"L3": {"differs"}, "L5": {"differs"}, "L7": {"differs"}, "L8": {"missing"}, "L10": {"agrees"}},
    },
    {
        "name": "honest agent",
        "source": "recording",
        "lines": lines(
            "ఈ policy కి ఏడాదికి లక్ష రూపాయలు, పది సంవత్సరాల పాటు కట్టాలి.",
            "ఇరవై ఏళ్ల తర్వాత పన్నెండు లక్షలు guaranteed గా వస్తాయి. Bonus మాత్రం guaranteed కాదు.",
            "రెండేళ్లు కట్టాక surrender చేస్తే, కట్టిన డబ్బులో ముప్పై శాతమే వస్తుంది.",
        ),
        "pages": samples.pages(),
        "expect": {"L1": {"agrees"}, "L2": {"agrees"}, "L3": {"agrees"}},
    },
    {
        "name": "loan exists, but with interest",
        "source": "recording",
        "lines": lines("Policy తీసుకున్న నెల రోజుల్లో మీకు వడ్డీ లేని loan ఇస్తాం."),
        "pages": with_loan_clause(),
        "expect": {"L1": {"differs"}},
    },
    {
        "name": "buyer retelling",
        "source": "retelling",
        "lines": [
            {**line, "speaker": ""}
            for line in lines("ఐదేళ్లు కడితే చాలని agent చెప్పారు.", "నా పాత policy bonus మూడు లక్షలు కూడా వస్తాయని చెప్పారు.")
        ],
        "pages": samples.pages(),
        "expect": {"L1": {"differs"}, "L2": {"missing"}},
    },
]
