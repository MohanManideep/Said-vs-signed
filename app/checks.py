"""Decide what we can safely tell the buyer.

The model proposes promises, clauses and verdicts by number. This module looks
up the words behind each number, so every quote is real, and falls back to
"not_sure" whenever something does not hold up.
"""
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from . import money, prompts
from .text import normalise, numbers, passages, pieces, plain, SCRIPTS, written_in
from .wording import rupees

ORDER = ["missing", "payment_years", "return", "guaranteed", "lock_in", "exit_loss", "other"]
VERDICT_ORDER = {"missing": 0, "differs": 0, "not_sure": 1, "agrees": 2}
MAX_POLICY_CHARS = 250_000
LINES_AT_ONCE = 6
LINES_BEFORE = 3
SHORTEST_LINE = 45  # characters; a shorter sentence means little by itself
_FREQUENCY_WORDS = {
    "yearly": r"(?<!half)(?<!half[ -])(yearly|annual|(every|each|per|a|policy) (policy )?year\b|per annum|\bp\.? ?a\.?(?!\w))",
    "half_yearly": r"half[ -]?yearly|every (six|6) months",
    "quarterly": r"quarter",
    "monthly": r"month",
    "single": r"single|one[ -]time|once",
}
# The prompt forbids it, but now and then a translation begins like this.
_NARRATED = re.compile(r"^the (seller|agent|speaker) (says|said|states)( that)?[ :,]+", re.I)
# A promise about taking money out early is broken only by a clause about that. What is paid at maturity does not settle it.
_WANTS_OUT = re.compile(r"withdraw|surrender|take (it |the |your |all |full |whole |entire |money |amount )*(out|back)", re.I)
# Cancelling in the first weeks and a regular income have their own clauses.
_OTHER_MONEY = re.compile(r"cancel|free[- ]?look|return (the|this|your|my) policy|\bdays\b|income|pension|(every|each|per) (year|month)", re.I)
_ON_LEAVING = re.compile(r"surrender|withdraw|encash|lock[- ]?in|paid[- ]up|laps|stop(s|ped)? paying|discontinu|early terminat|"
                         r"survival benefit|money[- ]?back|income (benefit|period)|guaranteed income|before (the )?(end|maturity|completion|expiry)", re.I)
_PAY_ONCE = re.compile(r"\bpay\w*\b.{0,60}\bonce\b|\b(one[- ]time|single) (payment|premium)|\bonce\b.{0,60}\bpay again", re.I)
_CONDITION = re.compile(r"\b(if|when|where|while|provided|unless|as long as)\b[^.]{0,80}\bnot\b[^.]{0,60}\b(surrender|laps|discontinu)\w*", re.I)


def _on_leaving(quote: str) -> bool:
    quote = _CONDITION.sub("", quote)  # "if the policy has not lapsed" is a condition, not a rule about leaving
    found = {m.group(0).lower() for m in _ON_LEAVING.finditer(quote)}
    if re.search(r"\b(die|dies|death)\b", quote, re.I):
        found = {x for x in found if not x.startswith("before")}
    return bool(found)


class CannotCheck(ValueError):
    pass


def page_text(page: dict) -> str:
    return "\n".join(plain(block["text"]) for block in page["blocks"])


def _clauses(pages: list[dict]) -> dict[int, dict]:
    """Number every passage of the policy, with its place on the page."""
    found = [
        {"page": p["page"], "quote": quote, "box": b["box"], "heading": len(quote) < 70 and not re.search(r"\d|[.:;,]$|</t[dr]>", b["text"])}
        for p in pages for b in p["blocks"] for quote in passages(b["text"])
    ]
    if sum(len(x["quote"]) for x in found) > MAX_POLICY_CHARS:
        raise CannotCheck("This policy is too long to check in one go.")
    return dict(enumerate(found, 1))


def _under(clauses: dict[int, dict], number: int) -> int:
    """A heading alone proves nothing, so move on to the rule below it."""
    while clauses[number]["heading"] and clauses.get(number + 1, {}).get("page") == clauses[number]["page"]:
        number += 1
    return number


def _numbered(items: dict[int, str]) -> str:
    return "\n".join(f"[{number}] {text}" for number, text in items.items())


def verified_facts(raw: dict, clauses: dict[int, dict]) -> dict:
    """Keep a figure only if the passage it points to really states it."""
    facts = {}
    for name in ["frequency", *prompts.FACT_NAMES]:
        fact = raw.get(name) or {}
        value, clause = fact.get("value"), clauses.get(fact.get("passage"))
        if value is None or not clause:
            continue
        if name == "frequency":
            stated = value in _FREQUENCY_WORDS and re.search(_FREQUENCY_WORDS[value], normalise(clause["quote"]))
        else:
            stated = float(value) in numbers(clause["quote"])
        if stated:
            facts[name] = {"value": value, "clause": clause, "page": clause["page"], "quote": clause["quote"]}
    return facts


def _read_facts(ask, clauses) -> tuple[dict, bool | None]:
    """Read the figures at least twice. A figure on which two readings disagree is not used."""
    policy = _numbered({i: x["quote"] for i, x in clauses.items()})

    def read(number):
        return verified_facts(ask(f"facts:{number}", prompts.READ_FACTS if number < 3 else prompts.READ_FACTS_AGAIN, policy, prompts.FACTS_SCHEMA) or {}, clauses)

    def early(number=1):
        # The first name is the one in the recorded answers.
        reply = ask("early_payout" if number == 1 else f"early_payout:{number}", prompts.EARLY_PAYOUT, policy, prompts.EARLY_PAYOUT_SCHEMA, think=True) or {}
        return {"yes": True, "no": False}.get(reply.get("pays_early"))

    *readings, pays_early = _each(lambda work: work(), [lambda: read(1), lambda: read(2), early])
    facts = _agreed(readings)
    if missing_figures(facts, None):
        # A reading now and then comes back empty or overlooks a figure, although the policy has it.
        readings += _each(read, [3, 4])
        facts = _agreed(readings)
    if pays_early is None:
        again = _each(early, [2, 3])
        pays_early = again[0] if again[0] == again[1] else None
    guaranteed, projected = facts.get("guaranteed_maturity"), facts.get("projected_maturity")
    if guaranteed and projected and projected["value"] <= guaranteed["value"]:
        del facts["projected_maturity"]  # the guaranteed amount, read a second time
    return facts, pays_early


def _agreed(readings: list[dict]) -> dict:
    """The figures on which every reading that found one agrees. One dissenting reading is outvoted by three."""
    facts = {}
    for name in ["frequency", *prompts.FACT_NAMES]:
        found = [reading[name] for reading in readings if name in reading]
        votes = Counter(x["value"] for x in found).most_common(1)
        if votes and (votes[0][1] == len(found) or votes[0][1] >= 3):
            facts[name] = next(x for x in found if x["value"] == votes[0][0])
    return facts


def missing_figures(facts: dict, pays_out_early) -> list[str]:
    """What we would still need to work out a yearly return. The visitor sees this instead of an empty place."""
    if pays_out_early:
        return ["early"]
    single = facts.get("frequency", {}).get("value") == "single"
    missing = [name for name in ("instalment", "frequency", "paying_years", "term_years") if name not in facts and not (single and name == "paying_years")]
    if "guaranteed_maturity" not in facts and "projected_maturity" not in facts:
        missing.append("maturity")
    return missing


def returns(facts: dict, pays_out_early) -> dict | None:
    needed = ("instalment", "frequency", "paying_years", "term_years")
    if "paying_years" not in facts and facts.get("frequency", {}).get("value") == "single":
        facts = facts | {"paying_years": {"value": 1}}  # a single premium has no payment term
    if pays_out_early is not False or any(name not in facts for name in needed):
        return None
    base = [facts[name]["value"] for name in needed]
    base[2], base[3] = int(base[2]), int(base[3])
    result = {
        "instalment": base[0],
        "frequency": base[1],
        "paying_years": base[2],
        "term_years": base[3],
        "total_paid": money.total_paid(*base[:3]),
    }
    for kind in ("guaranteed", "projected"):
        fact = facts.get(f"{kind}_maturity")
        if not fact:
            continue
        try:
            rate = money.yearly_return(*base, fact["value"])
        except ValueError:
            continue
        result[kind] = {"amount": fact["value"], "yearly_return": round(rate * 100, 1), "page": fact["page"]}
    return result if "guaranteed" in result or "projected" in result else None


def _each(work, items) -> list:
    """Ask several questions at the same time, keeping their order."""
    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(work, items))


def _split_line(line: dict) -> list[tuple[dict, str]]:
    """Cut a long turn into sentences. Each ends at the pause nearest to its likely time, so clips neither overlap nor cut a word."""
    texts = pieces(line["text"], SHORTEST_LINE, 300)
    start, end = line.get("start"), line.get("end")
    if len(texts) < 2 or start is None or end is None:
        return [(line, text) for text in texts]
    parts, total, before, first = [], sum(map(len, texts)), 0, start
    for text in texts:
        before += len(text)
        last = likely = start + (end - start) * before / total
        near = [p for p in line.get("pauses") or [] if first + 0.5 < p < end - 0.5 and abs(p - likely) < 2.5]
        if text is not texts[-1] and near:
            last = min(near, key=lambda p: abs(p - likely))
        parts.append(({**line, "start": round(first, 2), "end": round(last, 2)}, text))
        first = last
    return parts


def _same_figures(original: str, english: str) -> bool:
    """The model has turned 10,00,000 into 10,000,000. Amounts in figures must survive the translation."""
    return {x for x in numbers(original) if x >= 1000} <= numbers(english)


def _seller(ask, lines: list[dict]) -> str | None:
    """The speaker label of the seller. Asked for every few lines alone, the model sometimes swapped the two."""
    labels = {line.get("speaker") for line in lines} - {"", None}
    if len(labels) < 2:
        return None
    if "agent" in labels:
        return "agent"
    talk = "\n".join(f"Speaker {line['speaker']}: {line['text']}" for line in lines[:60] if line.get("speaker"))
    reply = ask("seller", prompts.WHO_SELLS, talk, prompts.who_sells_schema(sorted(labels)), think=True) or {}
    return reply.get("seller") if reply.get("seller") in labels else None


def _find_promises(ask, lines: list[dict], source: str, spoken: str = "te") -> list[dict]:
    seller = _seller(ask, lines) if source == "recording" else None
    parts = dict(enumerate((part for line in lines for part in _split_line(line)), 1))
    kind = "a recording of the sale" if source == "recording" else "the buyer's own retelling"

    find_promises = prompts.FIND_PROMISES.format(
        spoken="English" if spoken == "en" else f"{prompts.LANGUAGE_NAMES[spoken]} mixed with English")

    def look(first):
        last = min(first + LINES_AT_ONCE - 1, len(parts))
        shown = {}
        for i in range(max(1, first - LINES_BEFORE), last + 1):
            speaker = parts[i][0].get("speaker")  # a retelling has none, and a made-up label ends up in the translation
            if seller:
                speaker = "seller" if speaker == seller else "buyer"
            shown[i] = f"{speaker}: {parts[i][1]}" if speaker else parts[i][1]
        question = f"This is part of {kind}. Report on lines {first} to {last}.\n\n{_numbered(shown)}"
        found = {}
        # Three readings, because one alone now and then overlooks a promise. The later checks weigh each promise anyway.
        replies = _each(lambda reading: ask(f"promises:{first}:{reading}", find_promises, question, prompts.LINES_SCHEMA), (1, 2, 3))
        if not any(replies):
            raise CannotCheck("Sarvam's answer could not be read.")
        for reply in filter(None, replies):
            for item in {x["line"]: x for x in reply["lines"]}.values():
                if item["line"] not in range(first, last + 1):
                    continue  # invented
                # The model sometimes calls the seller's answer to a question a question.
                claim = item["kind"] == "claim" or (item["kind"] == "question" and "?" not in parts[item["line"]][1])
                by_seller = item["who"] == "seller" or (seller and parts[item["line"]][0].get("speaker") == seller)
                if not claim or not (by_seller or source == "retelling"):
                    continue
                kept = found.setdefault(item["line"], {**item, "readings": 0})
                kept["readings"] += 1
                if not _same_figures(parts[item["line"]][1], kept["english"]):
                    kept["english"] = item["english"]
                kept.setdefault("checks", []).append(item["check"])
                if item["check"] == "payment_years":
                    kept["check"] = "payment_years"
                if item["firm"] == "yes":
                    kept["firm"] = "yes"
                if kept["said_paying_years"] != item["said_paying_years"]:
                    kept["said_paying_years"] = None
        for item in found.values():
            votes = item.pop("checks")
            if item["check"] == "other" and votes[1:] and votes[-1] != "other" and votes.count(votes[-1]) > 1:
                item["check"] = votes[-1]  # one reading had no name for it, but two others agree on one
            if item["readings"] < 2:
                item["firm"] = "no"  # most readings saw no promise here, so never accuse on it
        return found

    found = {}
    for part in _each(look, range(1, len(parts) + 1, LINES_AT_ONCE)):
        found |= part
    promises = []
    for number in sorted(found):
        line, text = parts[number]
        item = {k: found[number][k] for k in ("english", "check", "firm", "said_paying_years")}
        if not _same_figures(text, item["english"]):
            item["english"] = text  # better no translation than a wrong amount
        item["english"] = _NARRATED.sub("", item["english"]).strip()
        item["english"] = item["english"][:1].upper() + item["english"][1:]
        promises.append({"id": len(promises) + 1, "line": line["id"], "quote": text, **item, "start": line.get("start"), "end": line.get("end")})
    return promises


def _brief(promise) -> str:
    return json.dumps({"quote": promise["quote"], "english": promise["english"]}, ensure_ascii=False)


def _worked_out(facts: dict, returned: dict | None) -> str:
    """The verified figures together, with the sums the model gets wrong done in code."""
    notes = []
    if all(name in facts for name in ("instalment", "frequency", "paying_years")):
        often = facts["frequency"]["value"].replace("_", "-")
        notes.append(f"The premium is {rupees(facts['instalment']['value'])}, paid {often}, for {facts['paying_years']['value']:.0f} years.")
    if returned:
        paid = returned["total_paid"]
        notes.append(f"All premiums together come to {rupees(paid)}.")
        if "guaranteed" in returned:
            amount = returned["guaranteed"]["amount"]
            notes.append(f"The guaranteed amount at maturity is {rupees(amount)}, which is {amount / paid:.2f} times the premiums.")
    return "\n\nWorked out from the policy:\n" + " ".join(notes) if notes else ""


def _judge(ask, promises, clauses, facts, sums, all_pages_read, report) -> list[dict]:
    policy = _numbered({i: x["quote"] for i, x in clauses.items()})

    times = Counter(x["quote"] for x in clauses.values())  # what stands on three pages or more is a page header

    def chosen_from(found):
        # The model sometimes lists the whole policy; then only its best passage means anything.
        listed = found["passages"] if len(found["passages"]) <= 8 else []
        chosen = list(dict.fromkeys(_under(clauses, i) for i in [found["best"], *listed] if i in clauses))
        return [i for i in chosen if times[clauses[i]["quote"]] < 3]

    def is_promise(promise) -> str | None:
        reply = ask(f"is_promise:{promise['id']}", prompts.IS_PROMISE, _brief(promise), prompts.IS_PROMISE_SCHEMA, think=True)
        return (reply or {}).get("promise")

    def clause_on_leaving(promise, reading, passage, chosen):
        """The best clause on taking money out, preferably one with a figure. None if the passages say nothing about it."""
        fitting = [i for i in dict.fromkeys([passage, *chosen]) if _on_leaving(clauses[i]["quote"])]
        fitting.sort(key=lambda i: not numbers(clauses[i]["quote"]))
        if not fitting or fitting[0] == passage:
            return passage if fitting else None
        pair = f"Promise:\n{_brief(promise)}\n\nPassages:\n{_numbered({fitting[0]: clauses[fitting[0]]['quote']})}"
        alone = ask(f"second_look:{promise['id']}:{reading}:alone", prompts.SECOND_LOOK, pair, prompts.SECOND_LOOK_SCHEMA, think=True) or {}
        if alone.get("relation") == "contradicts":
            return fitting[0]
        return passage if passage in fitting else None

    def compare(promise):
        """The model reads the policy up to three times. We return a verdict and clause that a second reader confirmed."""
        # The policy comes first so that Sarvam can reuse it between questions.
        question = f"Policy:\n{policy}{sums}\n\nPromise:\n{_brief(promise)}"
        doubtful, unread, disputed, seen = False, False, False, None
        early = (promise["check"] in ("lock_in", "exit_loss") or _WANTS_OUT.search(promise["english"])) and not _OTHER_MONEY.search(promise["english"])

        def about(clause):
            """Beside a doubt we show a clause only if a second reader tied it to the promise. A clause on maturity says nothing about leaving early."""
            return clause if clause and times[clause["quote"]] < 3 and (not early or _on_leaving(clause["quote"])) else None

        for reading in (1, 2, 3):
            if reading == 3 and (doubtful or not unread):
                break  # a third reading is only for a promise that the first two left open without doubting it
            found = ask(f"match:{promise['id']}:{reading}", prompts.MATCH, question, prompts.MATCH_SCHEMA)
            if not found:
                doubtful = True
                continue
            chosen = chosen_from(found)
            if found["verdict"] == "not_found":
                continue
            if not chosen:
                unread = True  # a verdict without evidence says nothing
                continue
            if found["verdict"] == "unclear":
                doubtful = True
                continue
            # This reader does not see the first verdict. It must agree and point to the clause.
            evidence = _numbered({i: clauses[i]["quote"] for i in sorted(chosen)})
            pair = f"Promise:\n{_brief(promise)}\n\nPassages:\n{evidence}{sums}"
            second = ask(f"second_look:{promise['id']}:{reading}", prompts.SECOND_LOOK, pair, prompts.SECOND_LOOK_SCHEMA, think=True) or {}
            if not second:
                unread = True  # no opinion; the next reading may settle it
                continue
            if not seen and second.get("relation") in ("supports", "contradicts") and second.get("passage") in chosen:
                seen = about(clauses[second["passage"]])
            wanted = {"agrees": "supports", "differs": "contradicts"}[found["verdict"]]
            if second.get("relation") == wanted and second.get("passage") in chosen:
                if found["verdict"] == "differs" and doubtful:
                    break  # an earlier reading saw it another way
                passage = second["passage"]
                if found["verdict"] == "differs" and early:
                    passage = clause_on_leaving(promise, reading, passage, chosen)
                    if passage is None:
                        unread = True  # for example only a clause on maturity; the next reading may find the right one
                        continue
                return found["verdict"], clauses[passage]
            disputed = True  # it found the subject, so the promise cannot be missing
            if found["verdict"] == "agrees" or second.get("relation") != "neither":
                doubtful = True
        if doubtful or unread or not all_pages_read:
            return "not_sure", seen
        # Both readings found nothing on the subject. A slower reader must say the same before we call it missing.
        again = ask(f"recheck:{promise['id']}", prompts.RECHECK_MISSING, question, prompts.RECHECK_SCHEMA, think=True) or {}
        if again.get("found") == "no" and is_promise(promise) != "yes":
            return None, None
        if again.get("found") == "no" and not disputed:
            return "missing", None
        return "not_sure", (about(clauses.get(again.get("passage"))) if again.get("found") == "yes" else None) or seen

    def fullest(years):
        """A clause that gives the payment years and the amount together says more than a line in a table."""
        amount = facts.get("instalment", {}).get("value")
        for clause in clauses.values():
            if {years["value"], amount} <= numbers(clause["quote"]) and re.search(r"premium pay(ment|ing) term", clause["quote"], re.I):
                return clause
        return years["clause"]

    def judge(promise):
        years, said = facts.get("paying_years"), promise["said_paying_years"]
        finding = {"promise": promise, "check": promise["check"], "by": "readers"}
        if promise["check"] == "payment_years" and said is not None and years:
            # Two verified numbers: compare them in code, without the model.
            verdict, clause = "agrees" if said == years["value"] else "differs", fullest(years)
            finding |= {"policy_years": int(years["value"]), "by": "years"}
        else:
            verdict, clause = compare(promise)
            if verdict == "differs" and said and years and said != years["value"] and years["value"] in numbers(clause["quote"]):
                # The model filed it under another heading, but the dispute is about the payment years.
                finding |= {"check": "payment_years", "policy_years": int(years["value"])}
            elif verdict == "differs" and (promise["check"] == "payment_years" or said == 1 or _PAY_ONCE.search(promise["english"])):
                # The right verdict, but perhaps on the amount alone. The clause with the years shows it best.
                term = [c for c in clauses.values() if re.search(r"premium pay(ment|ing) term\D{0,20}\b([2-9]|\d\d) years", c["quote"], re.I)]
                if years or (term and clause not in term):
                    clause = fullest(years) if years else max(term, key=lambda c: len(numbers(c["quote"])))
        # "It may be more" is a hope. Nobody can be held to it.
        if promise["firm"] == "no" and verdict in ("differs", "missing"):
            verdict = "not_sure"
        if verdict == "not_sure" and promise["check"] == "other" and is_promise(promise) == "no":
            verdict = None  # a greeting, for example
        return finding | {"verdict": verdict, "clause": clause}

    checked = iter(range(1, len(promises) + 1))

    def judge_and_report(promise):
        finding = judge(promise)
        report(promises=[next(checked), len(promises)])
        return finding

    report(promises=[0, len(promises)])
    return [finding for finding in _each(judge_and_report, promises) if finding["verdict"]]


def translations(ask, machine, findings: list[dict], spoken: str, language: str, ready=lambda text, found: None) -> dict:
    """The promises and clauses we show, in another language: {original: translation}. machine(text, language) is Sarvam Translate.

    Quick translations have turned "on death" into "if murdered", and 10 lakh into 20 lakh. So every figure must survive, and a
    second reader must find the same facts in both. Otherwise there is no entry, and the visitor sees only the original.
    ready(original, translation) is called as each one passes, so that a hard clause does not hold up the others.
    """
    wanted = {f["clause"]["quote"]: "clause" for f in findings if f["clause"]}
    if spoken != language:
        wanted |= {f["promise"]["quote"]: "promise" for f in findings if spoken == "en" or written_in(f["promise"]["quote"])}

    def by_model(kind, number, text, think):
        reply = ask(f"{kind}:{language}:{number}", prompts.translate(kind, language), text, prompts.TRANSLATION_SCHEMA, think=think) or {}
        return (reply.get("translation") or "").strip()

    def faithful(number, text, found):
        if written_in(found) != SCRIPTS[language] or not numbers(text) <= numbers(found):
            return False
        pair = f"Original:\n{text}\n\nTranslation:\n{found}"
        second = ask(f"faithful:{language}:{number}", prompts.FAITHFUL, pair, prompts.FAITHFUL_SCHEMA, think=True) or {}
        return second.get("faithful") == "yes"

    def translate(item):
        number, (text, kind) = item
        # Sarvam Translate is exact with policy language but embellishes speech, so speech goes straight to 105B with time to think.
        tries = [lambda: by_model(kind, number, text, False), lambda: by_model(kind, number, text, True)]
        if kind == "clause":
            tries.insert(1, lambda: machine(text, language))
        for attempt in tries:
            found = attempt()
            if faithful(number, text, found):
                ready(text, found)
                return found
        return None

    texts = _each(translate, enumerate(wanted.items(), 1))
    return {text: found for text, found in zip(wanted, texts, strict=True) if found}


def try_one(ask, sample_answer, text: str, pages: list[dict], spoken: str) -> dict:
    """One promise, against the sample policy. The policy's figures were read before, so only the promise needs the model."""
    def ask_or_know(name, *question, **options):
        known = name.startswith(("facts:", "early_payout"))
        return sample_answer(name, *question, **options) if known else ask(name, *question, **options)

    line = {"id": "L1", "speaker": "", "start": None, "end": None, "text": text}
    # As in a retelling, every word counts as the seller's.
    return run(ask_or_know, [line], pages, "retelling", None, date.today(), spoken)


def _rank(finding):
    kind = "missing" if finding["verdict"] == "missing" else finding["check"]
    return VERDICT_ORDER[finding["verdict"]], ORDER.index(kind)


def run(ask, lines: list[dict], pages: list[dict], source: str, received: date | None, today: date, spoken: str = "te",
        report=lambda **steps: None) -> dict:
    """ask(name, system, user, schema, think=False) is the only way to reach a model. It gives None if the reply is unusable.

    report(promises=[checked, found]) is called as the work moves on.
    """
    good_pages = [p for p in pages if p["ok"]]
    if not good_pages:
        raise CannotCheck("Sarvam could not read this policy.")
    all_pages_read = len(good_pages) == len(pages)
    clauses = _clauses(good_pages)
    facts, pays_early = _read_facts(ask, clauses)
    returned = returns(facts, pays_early)
    promises = _find_promises(ask, lines, source, spoken)
    findings = _judge(ask, promises, clauses, facts, _worked_out(facts, returned), all_pages_read, report) if promises else []
    findings.sort(key=_rank)

    free_look = facts.get("free_look_days")
    deadline = None
    if free_look:
        deadline = {"window_days": int(free_look["value"]), "page": free_look["page"], "quote": free_look["quote"]}
        if received:
            deadline |= money.cancel_by(received, int(free_look["value"]), today)
    return {
        "source": source,
        "findings": findings,
        "returns": returned,
        "returns_missing": [] if returned else missing_figures(facts, pays_early is not False) or ["unclear"],
        "deadline": deadline,
        "pages_total": len(pages),
        "pages_read": len(good_pages),
    }
