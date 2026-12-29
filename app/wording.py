"""Fixed sentences for results, the spoken summary and the letter.

The buyer never reads free text written by a model. Only quotes, their
translations and these templates are shown.
"""
from datetime import date

from .words import WORDS, say


def rupees(amount: float) -> str:
    whole = str(int(round(amount)))
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "₹" + ",".join([*groups, tail])


def _in_all(key: str, **numbers) -> dict:
    return {language: say(language, key, **numbers) for language in WORDS}


def headline(finding: dict) -> dict:
    verdict, check = finding["verdict"], finding["check"]
    said, policy = finding["promise"]["said_paying_years"], finding.get("policy_years")
    if verdict == "differs" and check == "payment_years" and said and policy:
        key = "told_once" if said == 1 else "asks_once" if policy == 1 else "told_years"
        return _in_all(key, said=said, policy=policy)
    return _in_all(check if verdict == "differs" else verdict)


def summary(result: dict) -> dict:
    problems = [f for f in result["findings"] if f["verdict"] in ("differs", "missing")]
    unsure = sum(f["verdict"] == "not_sure" for f in result["findings"])
    parts = []

    def add(key, one=None, n=None, **numbers):
        parts.append(_in_all(one) if one and n == 1 else _in_all(key, n=n, **numbers))

    incomplete = result.get("pages_read", 0) < result.get("pages_total", 0)
    if incomplete:
        add("incomplete")  # first, so that nobody takes the rest for an all-clear
    if not result["findings"]:
        add("no_promises")
    elif problems:
        add("problems", "one_problem", len(problems))
        absent = sum(f["verdict"] == "missing" for f in problems)
        alone = len(problems) == 1
        if absent and not alone:
            # "This promise" makes no sense when only heard, so give a count.
            add("absent", "one_absent", absent)
        for finding in problems:
            if finding["verdict"] == "missing" and not alone:
                continue
            line = headline(finding)
            if line not in parts:
                parts.append(line)
    elif not unsure and not incomplete:
        add("all_match")
    if unsure:
        more = "_more" if problems else ""
        add("unsure" + more, "one_unsure" + more, unsure)
    guaranteed = (result["returns"] or {}).get("guaranteed")
    if guaranteed:
        add("rate", rate=guaranteed["yearly_return"])
    left = (result["deadline"] or {}).get("days_left", -1)
    if left == 0:
        add("last_day")
    elif left > 0:
        add("days", "one_day", left)
    return {language: " ".join(part[language] for part in parts) for language in WORDS}


def clock(seconds) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def letter(result: dict, received: date | None, today: date) -> str:
    recording = result["source"] == "recording"
    problems = [f for f in result["findings"] if f["verdict"] in ("differs", "missing")]
    points = []
    for number, finding in enumerate(problems, 1):
        promise, clause = finding["promise"], finding["clause"]
        when = f" (recording, {clock(promise['start'])})" if recording and promise.get("start") is not None else ""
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
    demo = "DEMONSTRATION ONLY. This sale and policy are made up. Do not send this letter.\n\n" if result.get("prepared") else ""
    return demo + f"""{today.strftime("%d %B %Y")}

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
