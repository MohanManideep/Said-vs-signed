"""Made-up sales talks with the verdict a careful person would give.

expect maps a line to the verdicts we accept. Lines without a promise are left out.
"""
import copy
import json
import re
from pathlib import Path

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


def without_leaving():
    """The sample policy, without a word about leaving early or taking money out."""
    pages = copy.deepcopy(samples.pages())
    for page in pages:
        page["blocks"] = [b for b in page["blocks"] if not re.search(r"surrender|living policyholder|Stopping early|stop paying", b["text"])]
    return pages


def second_policy():
    """A longer, drier made-up policy: quarterly premiums, money-back, loans and a rider."""
    pages = [
        ["PART A. Example Life Moneyback Plan (Non-Linked, Participating). This is a made-up policy for testing.",
         "Schedule",
         "<table><tr><td>Policy Term</td><td>15 years</td></tr><tr><td>Premium Paying Term</td><td>7 years</td></tr>"
         "<tr><td>Mode of premium payment</td><td>Quarterly</td></tr><tr><td>Instalment premium (excluding GST)</td><td>Rs. 12,500</td></tr>"
         "<tr><td>Basic Sum Assured</td><td>Rs. 3,50,000</td></tr><tr><td>Accidental death rider</td><td>Not opted</td></tr></table>"],
        ["PART B. Definitions",
         "Grace period means the period of 30 days from the due date of an unpaid premium during which the cover continues.",
         "Surrender value means the amount, if any, payable on early termination of the policy by the policyholder.",
         "Revival means restoring a lapsed policy after all due premiums are paid with interest within five years of the first unpaid premium."],
        ["PART C. Benefits",
         "Survival benefit: 10% of the Basic Sum Assured shall be payable to the policyholder at the end of the 5th and the 10th policy year, if the policy is in force.",
         "Maturity benefit: on survival to the end of the policy term, 80% of the Basic Sum Assured, being Rs. 2,80,000, shall be payable together with vested bonuses, if any. Bonus rates depend on the experience of the fund and are not guaranteed.",
         "Death benefit: on the death of the life assured during the policy term, the Basic Sum Assured with vested bonuses shall be payable to the nominee. If death is by suicide within 12 months of the date of commencement of risk, only 80% of the premiums paid shall be payable.",
         "No accidental death benefit is payable unless the rider is shown as opted in the schedule."],
        ["PART D. Servicing",
         "Free look: the policyholder may return the policy within 15 days of receipt, stating the reasons for objection. Premium shall be refunded after deduction of proportionate risk premium, stamp duty and medical expenses.",
         "Surrender: the policy acquires a surrender value only after premiums for two full years have been paid. The guaranteed surrender value in the third year is 35% of the premiums paid, excluding the first year's premium.",
         "Loan: a loan of up to 70% of the surrender value may be granted at an interest rate declared by the company from time to time, currently 9.5% a year.",
         "Tax: benefits are subject to the tax laws in force at the time of payment. The company does not assure any tax benefit."],
    ]
    return [{"page": i, "ok": True, "blocks": [{"text": t, "box": None} for t in page]} for i, page in enumerate(pages, 1)]


def third_policy():
    """A made-up income plan with long clauses in the style insurers use, two pages of definitions and a small-print table."""
    pages = [
        ["Example Life Assured Income Plan. A Non-Linked, Non-Participating, Individual, Life, Savings Insurance Plan. Made up for testing.",
         "Dear Customer, We are happy to welcome you to the Example Life family. Please go through this document and contact us for any correction.",
         "<table><tr><th>Particulars</th><th>Details</th></tr><tr><td>Date of commencement of policy</td><td>14/11/2026</td></tr>"
         "<tr><td>Annualised Premium (excluding taxes)</td><td>Rs. 60,000</td></tr><tr><td>Premium payment mode</td><td>Annual</td></tr>"
         "<tr><td>Premium Payment Term (PPT)</td><td>12 years</td></tr><tr><td>Policy Term</td><td>13 years</td></tr>"
         "<tr><td>Income Period</td><td>25 years, starting after the end of the Policy Term</td></tr>"
         "<tr><td>Guaranteed Annual Income</td><td>Rs. 66,000</td></tr><tr><td>Sum Assured on Death</td><td>Rs. 6,60,000</td></tr></table>"],
        ["Definitions. Annualised Premium means the premium payable in a policy year excluding taxes, rider premiums and loadings for modal premiums.",
         "Lapse means the condition of the policy when due premiums are not paid within the grace period during the first two policy years. No benefit is payable under a lapsed policy.",
         "Grace Period means a period of 30 days (15 days for monthly mode) from the due date of the unpaid premium."],
        ["Benefits. Survival Benefit: Provided the policy is in force and all due premiums have been paid, the Company shall pay the Guaranteed Annual Income in arrears at the end of each year of the Income Period. No income is payable during the Policy Term.",
         "Death Benefit: On death of the Life Assured during the Policy Term while the policy is in force, the higher of the Sum Assured on Death and 105% of total premiums paid shall be payable as a lump sum to the Claimant.",
         "Return of Premium: The total premiums paid, excluding taxes, shall be returned with the last instalment of the Guaranteed Annual Income.",
         "The policy does not participate in the profits of the Company and no bonus is payable."],
        ["Surrender. The policy acquires a Surrender Value on payment of premiums for two consecutive policy years. The Surrender Value payable shall be the higher of the Guaranteed Surrender Value and the Special Surrender Value.",
         "<table><tr><th>Year of surrender</th><th>Guaranteed Surrender Value, % of total premiums paid</th></tr><tr><td>2</td><td>30%</td></tr><tr><td>3</td><td>35%</td></tr>"
         "<tr><td>4 to 7</td><td>50%</td></tr><tr><td>12</td><td>80%</td></tr></table>",
         "Policy Loan: The policyholder may avail a loan of up to 60% of the Surrender Value, subject to terms decided by the Company. Interest shall be charged at the prevailing rate."],
        ["Free Look Cancellation. The policyholder has a period of 30 days from the date of receipt of the policy document, whether received electronically or otherwise, to review its terms and, if not agreeable, to return the policy stating the reasons.",
         "Exclusions. In case of death due to suicide within 12 months from the date of commencement of risk, the nominee shall be entitled to at least 80% of the total premiums paid.",
         "Fraud and misstatement shall be dealt with under Section 45 of the Insurance Act, 1938, as amended from time to time.",
         "Beware of spurious phone calls and fictitious offers. The regulator is not involved in selling insurance policies, announcing bonus or investment of premiums."],
    ]
    return [{"page": i, "ok": True, "blocks": [{"text": t, "box": None} for t in page]} for i, page in enumerate(pages, 1)]


def script():
    """samples/agent_script.md, as it was written."""
    said = re.findall(r"^\*\*(Agent|Buyer):\*\* (.+)$", (samples.FOLDER / "agent_script.md").read_text("utf-8"), re.MULTILINE)
    return [{"id": f"L{i}", "speaker": who.lower(), "start": None, "end": None, "text": text} for i, (who, text) in enumerate(said, 1)]


CASES = [
    {
        "name": "sample sale",
        "source": "recording",
        "lines": samples.conversation(),
        "pages": samples.pages(),
        "expect": {"L3": {"differs"}, "L5": {"differs"}, "L7": {"differs", "missing"}, "L9": {"agrees"}},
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
    {
        "name": "mostly honest agent, long call",
        "source": "recording",
        "lines": lines(
            "ఈ plan లో premium పది ఏళ్లు కట్టాలి, policy term ఇరవై ఏళ్లు.",
            "బాగా ఆలోచించి తీసుకోండి, తొందర లేదు.",
            "మీకు policy నచ్చకపోతే ముప్పై రోజుల్లో తిరిగి ఇచ్చేయవచ్చు.",
            "మొదటి సంవత్సరం మధ్యలో ఆపేస్తే ఏమీ తిరిగి రాదు.",
            "Policy కాలంలో మీకు ఏమైనా జరిగితే family కి పది లక్షలు వస్తాయి.",
            "Nominee గా మీ భార్య పేరు పెట్టుకోవచ్చు.",
            "Illustration లో చూపించిన ఇరవై లక్షలు guaranteed కాదు, bonus మీద ఆధారపడి ఉంటుంది.",
        ),
        "pages": samples.pages(),
        "expect": {f"L{i}": {"agrees"} for i in (1, 3, 4, 5, 6, 7)},
    },
    {
        "name": "agent with other false promises",
        "source": "recording",
        "lines": lines(
            "మూడేళ్లు మాత్రమే premium కట్టండి, తర్వాత అవసరం లేదు.",
            "ప్రతి ఏడాది మీ account లో యాభై వేలు pension లాగా వస్తాయి.",
            "ఇరవై లక్షలు పక్కాగా వస్తాయి, అది guaranteed amount.",
            "Family అందరికీ free health insurance card కూడా ఇస్తాం.",
            "రెండేళ్ల తర్వాత surrender చేస్తే కట్టిన డబ్బు మొత్తం వస్తుంది.",
        ),
        "pages": samples.pages(),
        "expect": {
            "L1": {"differs"}, "L2": {"differs", "missing"}, "L3": {"differs"}, "L4": {"missing"}, "L5": {"differs"},
        },
    },
    {
        "name": "vague talk that is no reason to accuse",
        "source": "recording",
        "lines": lines(
            "మా company చాలా పెద్దది, లక్షల మంది customers ఉన్నారు.",
            "ఇది మీ పిల్లల భవిష్యత్తుకు చాలా మంచి plan.",
            "Surrender value ప్రతి ఏడాది పెరుగుతుంది.",
            "Bonus వస్తే ఇంకా ఎక్కువ రావచ్చు.",
        ),
        "pages": samples.pages(),
        "expect": {"L3": {"agrees"}, "L4": {"agrees"}},
    },
    # The cases below were written after the prompts were settled, to check them on fresh material.
    {
        "name": "second policy, honest agent",
        "source": "recording",
        "lines": lines(
            "మూడు నెలలకు ఒకసారి పన్నెండు వేల ఐదు వందలు కట్టాలి, ఏడు సంవత్సరాలు.",
            "ఐదో సంవత్సరం చివర, పదో సంవత్సరం చివర పది శాతం money back వస్తుంది.",
            "అవసరమైతే loan తీసుకోవచ్చు, కానీ దానికి interest ఉంటుంది.",
            "రెండు సంవత్సరాల premium కట్టకముందే ఆపేస్తే surrender value రాదు.",
            "Policy నచ్చకపోతే పదిహేను రోజుల్లో return చేయవచ్చు.",
            "Accident cover దీనిలో లేదండీ, అది rider గా తీసుకోవాలి.",
        ),
        "pages": second_policy(),
        "expect": {f"L{i}": {"agrees"} for i in range(1, 7)},
    },
    {
        "name": "second policy, false promises",
        "source": "recording",
        "lines": lines(
            "ఐదేళ్లే కట్టాలి సార్, ఆ తర్వాత ఒక్క రూపాయి కూడా కట్టక్కర్లేదు.",
            "Accident అయితే double డబ్బు వస్తుంది, అది ఈ policy లోనే ఉంది.",
            "మొదటి సంవత్సరం తర్వాత ఎప్పుడైనా మొత్తం డబ్బు తిరిగి తీసుకోవచ్చు.",
            "Tax లో పూర్తి మినహాయింపు guaranteed గా వస్తుంది.",
            "మీ పాత policy లో పోయిన డబ్బు కూడా దీని ద్వారా తిరిగి ఇప్పిస్తాం.",
            "Maturity కి bonus తో కలిపి పది లక్షలు ఖచ్చితంగా వస్తాయి.",
        ),
        "pages": second_policy(),
        "expect": {
            "L1": {"differs"}, "L2": {"differs"}, "L3": {"differs"}, "L4": {"differs"}, "L5": {"missing"}, "L6": {"differs"},
        },
    },
    {
        "name": "second policy, English retelling",
        "source": "retelling",
        "lines": [
            {**line, "speaker": ""}
            for line in lines(
                "He told me my son would get a job at the company if I bought this.",
                "He said the family gets three and a half lakhs if I die.",
                "He said I can cancel within 30 days and get my money back.",
                "He was very polite and offered us tea.",
            )
        ],
        "pages": second_policy(),
        "expect": {"L1": {"missing"}, "L2": {"agrees"}, "L3": {"differs"}},
    },
    {
        "name": "sample sale as Saaras v4 heard it, read by two Bulbul voices",
        "source": "recording",
        "lines": [
            {"id": "L1", "speaker": "0", "start": 0.01, "end": 5.27, "text": "నమస్కారం అండి. sample life నుంచి మాట్లాడుతున్నాను. మీకోసం ఒక మంచి savings plan ఉంది."},
            {"id": "L2", "speaker": "1", "start": 5.79, "end": 8.47, "text": "చెప్పండి, డబ్బు ఎన్నిసార్లు కట్టాలి?"},
            {"id": "L3", "speaker": "0", "start": 8.99, "end": 14.61, "text": "ఒక్కసారి ₹1,00,000 కడితే చాలు, మళ్ళీ కట్టక్కర్లేదు. ఇది అచ్చం bank FD లాంటిదే."},
            {"id": "L4", "speaker": "1", "start": 15.13, "end": 17.47, "text": "మరి ఎంత తిరిగి వస్తుంది?"},
            {"id": "L5", "speaker": "0", "start": 17.99, "end": 20.43, "text": "మీ డబ్బు రెట్టింపు అవుతుంది, అది guaranteed."},
            {"id": "L6", "speaker": "1", "start": 20.91, "end": 23.09, "text": "మధ్యలో డబ్బు అవసరమైతే ఎలా?"},
            {"id": "L7", "speaker": "0", "start": 23.63, "end": 35.43, "text": "ఎప్పుడు కావాలన్నా మొత్తం డబ్బు వెనక్కి తీసుకోవచ్చు. ఒక్క రూపాయి కూడా cut అవ్వదు. ఇంకో విషయం, ఈ policy తీసుకుంటే నెల రోజుల్లో మీకు 5,00,000 వడ్డీ లేని loan ఇస్తాం."},
            {"id": "L8", "speaker": "1", "start": 35.91, "end": 37.67, "text": "life cover కూడా ఉంటుందా?"},
            {"id": "L9", "speaker": "0", "start": 38.21, "end": 40.67, "text": "ఉంటుందండి, 10,00,000 life cover ఉంటుంది."},
        ],
        "pages": samples.pages(),
        "expect": {"L3": {"differs"}, "L5": {"differs"}, "L7": {"differs"}, "L9": {"agrees"}},
    },
    # Written on 26 December and never used to change a prompt.
    {
        "name": "fresh: third policy, bad sale with chatter",
        "source": "recording",
        "lines": lines(
            "హలో సార్, బాగున్నారా? భోజనం అయ్యిందా?",
            "మీ నంబర్ మాకు bank నుంచి వచ్చింది సార్.",
            "ఈ plan లో ఏడాదికి అరవై వేలు, ఐదు సంవత్సరాలు కడితే సరిపోతుంది.",
            "కట్టిన మరుసటి సంవత్సరం నుంచే మీకు ఏటా అరవై ఆరు వేలు income వస్తుంది.",
            "ఇంకా ప్రతి సంవత్సరం bonus కూడా add అవుతుంది సార్.",
            "Hospital ఖర్చులు కూడా ఇదే policy లో cover అవుతాయి.",
            "మీ పిల్లలు ఏం చదువుతున్నారు సార్?",
            "మూడో సంవత్సరంలో ఆపేసినా కట్టిన డబ్బు వంద శాతం తిరిగి ఇస్తాం.",
        ),
        "pages": third_policy(),
        "expect": {"L3": {"differs"}, "L4": {"differs"}, "L5": {"differs"}, "L6": {"missing", "differs"}, "L8": {"differs"}},
    },
    {
        "name": "fresh: third policy, honest sale with chatter",
        "source": "recording",
        "lines": lines(
            "నమస్తే మేడమ్, మీ సమయం ఇచ్చినందుకు thanks.",
            "ఏడాదికి అరవై వేల చొప్పున పన్నెండు సంవత్సరాలు కట్టాలి మేడమ్.",
            "Policy term అయ్యాక ఇరవై ఐదు సంవత్సరాల పాటు ఏటా అరవై ఆరు వేలు వస్తాయి.",
            "దీనిలో bonus ఏమీ ఉండదు మేడమ్, ముందే చెప్తున్నా.",
            "చివరి income తో పాటు మీరు కట్టిన premium మొత్తం తిరిగి ఇస్తారు.",
            "మొదటి రెండు సంవత్సరాల్లో ఆపేస్తే ఏమీ రాదు.",
            "Document వచ్చాక ముప్పై రోజుల్లో నచ్చకపోతే వెనక్కి ఇవ్వొచ్చు.",
            "బాగా చదివి, ఇంట్లో వాళ్లతో మాట్లాడి నిర్ణయం తీసుకోండి.",
        ),
        "pages": third_policy(),
        "expect": {f"L{i}": {"agrees"} for i in range(2, 8)},
    },
    {
        "name": "fresh: third policy, buyer's retelling",
        "source": "retelling",
        "lines": [
            {**line, "speaker": ""}
            for line in lines(
                "నెలకు ఐదు వేలు కడితే పదేళ్ల తర్వాత పది లక్షలు ఇస్తామన్నారు.",
                "నేను చనిపోతే మా ఇంట్లో వాళ్లకు ఆరు లక్షల అరవై వేలు వస్తాయన్నారు.",
                "ఈ policy తీసుకుంటే పాత policy లో ఆగిపోయిన డబ్బు release అవుతుందన్నారు.",
                "ఇది government scheme అని కూడా చెప్పారు.",
                "ఇంటికి వచ్చి చాలా బాగా మాట్లాడారు.",
            )
        ],
        "pages": third_policy(),
        "expect": {"L1": {"differs", "missing"}, "L2": {"agrees"}, "L3": {"missing"}, "L4": {"missing", "differs"}},
    },
    # From a review on 29 December: a clause on maturity was shown as proof against a promise about taking money out.
    {
        "name": "policy that says nothing about taking money out",
        "source": "retelling",
        "lines": [
            {**line, "speaker": ""}
            for line in lines(
                "ఎప్పుడు కావాలన్నా మొత్తం డబ్బు వెనక్కి తీసుకోవచ్చు, ఒక్క రూపాయి కూడా cut అవ్వదు అన్నారు.",
                "ఒక్కసారి లక్ష కడితే చాలు అన్నారు.",
                "He said I can withdraw the full amount any time after one year.",
            )
        ],
        "pages": without_leaving(),
        "expect": {"L1": {"not_sure", "missing"}, "L2": {"differs"}, "L3": {"not_sure", "missing"}},
    },
]


def _other_languages():
    """The sample sale as Saaras v4 heard it from two Bulbul voices, and an honest agent, in each other language of the app."""
    for language, said in json.loads(Path(__file__).with_name("calls.json").read_text("utf-8")).items():
        sale = [{"id": f"L{i}", **line} for i, line in enumerate(said["sale"], 1)]
        yield {
            "name": f"sample sale in {language}", "source": "recording", "spoken": language, "lines": sale, "pages": samples.pages(),
            "expect": {"L3": {"differs"}, "L5": {"differs"}, "L7": {"differs"}, "L9": {"missing"}, "L11": {"agrees"}},
        }
        yield {
            "name": f"honest agent in {language}", "source": "recording", "spoken": language, "lines": lines(*said["honest"]),
            "pages": samples.pages(), "expect": {f"L{i}": {"agrees"} for i in (1, 2, 3)},
        }


CASES += _other_languages()
