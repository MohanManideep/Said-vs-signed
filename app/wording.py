"""Fixed sentences for results, the spoken summary and the letter.

The buyer never reads free text written by a model. Only quotes, their
translations and these templates are shown.
"""
from datetime import date

HEADLINES = {
    "missing": ("We could not find this promise in the policy.", "ఈ మాట పాలసీలో మాకు కనిపించలేదు."),
    "not_sure": (
        "We are not sure about this one. Ask the insurer in writing.",
        "దీని గురించి మాకు కచ్చితంగా తెలియడం లేదు. కంపెనీని రాతపూర్వకంగా అడగండి.",
    ),
    "agrees": ("This matches the policy.", "ఇది పాలసీతో సరిపోతోంది."),
    "return": ("The policy describes the return differently.", "తిరిగి వచ్చే డబ్బు గురించి పాలసీలో వేరేగా ఉంది."),
    "guaranteed": (
        "The policy does not guarantee everything you were told.",
        "గ్యారంటీ అని చెప్పినదంతా పాలసీలో గ్యారంటీగా లేదు.",
    ),
    "lock_in": ("The policy limits when you can take money out.", "డబ్బు ఎప్పుడు తీసుకోవచ్చో పాలసీలో పరిమితి ఉంది."),
    "exit_loss": (
        "Under the policy, leaving early can cost you money.",
        "పాలసీ ప్రకారం, మధ్యలో ఆపేస్తే మీరు డబ్బు నష్టపోవచ్చు.",
    ),
    "payment_years": ("The policy has different payment terms.", "ఎన్ని సంవత్సరాలు కట్టాలో పాలసీలో వేరేగా ఉంది."),
    "other": ("The policy says something different.", "పాలసీలో వేరేగా ఉంది."),
}


def rupees(amount: float) -> str:
    whole = str(int(round(amount)))
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "₹" + ",".join([*groups, tail])


def headline(finding: dict) -> dict:
    verdict, check = finding["verdict"], finding["check"]
    said, policy = finding["promise"]["said_paying_years"], finding.get("policy_years")
    if verdict == "differs" and check == "payment_years" and said and policy:
        if said == 1:
            return {
                "en": f"You were told to pay once. The policy asks for payments for {policy} years.",
                "te": f"ఒక్కసారి కడితే చాలని చెప్పారు. పాలసీ ప్రకారం {policy} సంవత్సరాలు కట్టాలి.",
            }
        if policy == 1:
            return {
                "en": f"You were told to pay for {said} years. The policy asks for one payment.",
                "te": f"{said} సంవత్సరాలు కట్టాలని చెప్పారు. పాలసీ ప్రకారం ఒక్కసారి కడితే చాలు.",
            }
        return {
            "en": f"You were told to pay for {said} years. The policy says {policy} years.",
            "te": f"{said} సంవత్సరాలు కట్టాలని చెప్పారు. పాలసీలో {policy} సంవత్సరాలు అని ఉంది.",
        }
    en, te = HEADLINES[check if verdict == "differs" else verdict]
    return {"en": en, "te": te}


def summary(result: dict) -> dict:
    problems = [f for f in result["findings"] if f["verdict"] in ("differs", "missing")]
    unsure = sum(f["verdict"] == "not_sure" for f in result["findings"])
    en, te = [], []
    if not result["findings"]:
        en.append("We did not find any clear promises to check.")
        te.append("పరిశీలించడానికి స్పష్టమైన హామీలు మాకు కనిపించలేదు.")
    elif problems:
        one = len(problems) == 1
        en.append(f"{len(problems)} {'promise does' if one else 'promises do'} not match your policy.")
        te.append("ఒక హామీ మీ పాలసీతో సరిపోలడం లేదు." if one else f"{len(problems)} హామీలు మీ పాలసీతో సరిపోలడం లేదు.")
        absent = sum(f["verdict"] == "missing" for f in problems)
        if absent and not one:
            # "This promise" makes no sense when only heard, so give a count.
            en.append(f"We could not find {'one' if absent == 1 else absent} of them in the policy at all.")
            te.append(f"వాటిలో {'ఒకటి' if absent == 1 else absent} పాలసీలో అసలు కనిపించలేదు.")
        for finding in problems:
            if finding["verdict"] == "missing" and not one:
                continue
            line = headline(finding)
            if line["en"] not in en:
                en.append(line["en"])
                te.append(line["te"])
    elif not unsure:
        en.append("Every promise we checked matches your policy.")
        te.append("మేము చూసిన హామీలన్నీ మీ పాలసీతో సరిపోతున్నాయి.")
    if unsure:
        en.append(f"We are not sure about {unsure} more." if problems else f"We are not sure about {unsure}.")
        te.append(f"{unsure} విషయాల గురించి మాకు కచ్చితంగా తెలియడం లేదు." if unsure > 1 else "ఒక విషయం గురించి మాకు కచ్చితంగా తెలియడం లేదు.")
    guaranteed = (result["returns"] or {}).get("guaranteed")
    if guaranteed:
        rate = guaranteed["yearly_return"]
        en.append(f"The guaranteed amount works out to about {rate}% a year.")
        te.append(f"గ్యారంటీ ఉన్న మొత్తం మీద రాబడి సంవత్సరానికి సుమారు {rate} శాతం మాత్రమే.")
    deadline = result["deadline"] or {}
    if deadline.get("days_left", -1) >= 0:
        days = deadline["days_left"]
        en.append("Today is the last day to cancel." if days == 0 else f"You have {days} {'day' if days == 1 else 'days'} left to cancel.")
        te.append("పాలసీ రద్దు చేసుకోవడానికి ఈ రోజే చివరి రోజు." if days == 0 else f"పాలసీ రద్దు చేసుకోవడానికి మీకు ఇంకా {days} రోజులు ఉన్నాయి.")
    return {"en": " ".join(en), "te": " ".join(te)}


def _clock(seconds) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def letter(result: dict, received: date | None, today: date) -> str:
    recording = result["source"] == "recording"
    problems = [f for f in result["findings"] if f["verdict"] in ("differs", "missing")]
    points = []
    for number, finding in enumerate(problems, 1):
        promise, clause = finding["promise"], finding["clause"]
        when = f" (recording, {_clock(promise['start'])})" if recording and promise.get("start") is not None else ""
        said = f"{number}. {'I was told' if recording else 'As I recall, I was told'}{when}: \"{promise['english']}\""
        if clause:
            points.append(f"{said}\n   The policy says (page {clause['page']}): \"{clause['quote']}\"")
        else:
            points.append(f"{said}\n   I could not find this in the policy document.")
    received_text = received.strftime("%d %B %Y") if received else "[date you received the policy]"
    window = (result["deadline"] or {}).get("window_days")
    period = f"the {window}-day free-look period" if window else "the free-look period"
    reasons = (
        "The policy does not match what I was told when I bought it:\n\n" + "\n\n".join(points)
        if points
        else "[Write your reason here.]"
    )
    return f"""{today.strftime("%d %B %Y")}

To: The Grievance Officer
[Insurance company name and address]

Subject: Request to cancel policy no. [policy number] in the free-look period

Dear Sir or Madam,

I received this policy on {received_text}. I want to cancel it within {period} and get my premium refunded under the policy terms.

{reasons}

Please confirm in writing that you received this request, the refund amount, any deductions, and the payment date.

Yours faithfully,

[Your name]
[Phone number and address]
"""
