"""Decide what we can safely tell the buyer.

The model proposes promises, clauses and verdicts by number. This module looks
up the words behind each number, so every quote is real, and falls back to
"not_sure" whenever something does not hold up.
"""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from . import money, prompts
from .text import normalise, numbers, passages, pieces, plain
from .wording import rupees

ORDER = ["missing", "payment_years", "return", "guaranteed", "lock_in", "exit_loss", "other"]
VERDICT_ORDER = {"missing": 0, "differs": 0, "not_sure": 1, "agrees": 2}
MAX_POLICY_CHARS = 250_000
LINES_AT_ONCE = 6
LINES_BEFORE = 3
SHORTEST_LINE = 45  # characters; a shorter sentence means little by itself
_FREQUENCY_WORDS = {
    "yearly": r"(?<!half)(?<!half[ -])(yearly|annual|every year|each year|per year)",
    "half_yearly": r"half[ -]?yearly|every (six|6) months",
    "quarterly": r"quarter",
    "monthly": r"month",
    "single": r"single|one[ -]time|once",
}


class CannotCheck(ValueError):
    pass


def page_text(page: dict) -> str:
    return "\n".join(plain(block["text"]) for block in page["blocks"])


def _clauses(pages: list[dict]) -> dict[int, dict]:
    """Number every passage of the policy, with its place on the page."""
    found = [{"page": p["page"], "quote": quote, "box": b["box"]} for p in pages for b in p["blocks"] for quote in passages(b["text"])]
    if sum(len(x["quote"]) for x in found) > MAX_POLICY_CHARS:
        raise CannotCheck("This policy is too long to check in one go.")
    return dict(enumerate(found, 1))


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
        return verified_facts(ask(f"facts:{number}", prompts.READ_FACTS, policy, prompts.FACTS_SCHEMA) or {}, clauses)

    def early():
        reply = ask("early_payout", prompts.EARLY_PAYOUT, policy, prompts.EARLY_PAYOUT_SCHEMA, think=True) or {}
        return {"yes": True, "no": False}.get(reply.get("pays_early"))

    *readings, pays_early = _each(lambda work: work(), [lambda: read(1), lambda: read(2), early])
    if not all(readings):
        # Now and then a reading comes back empty although the policy has the figures.
        readings += _each(read, [3, 4])
    facts = {}
    for name in ["frequency", *prompts.FACT_NAMES]:
        found = [reading[name] for reading in readings if name in reading]
        if found and all(x["value"] == found[0]["value"] for x in found):
            facts[name] = found[0]
    guaranteed, projected = facts.get("guaranteed_maturity"), facts.get("projected_maturity")
    if guaranteed and projected and projected["value"] <= guaranteed["value"]:
        del facts["projected_maturity"]  # the guaranteed amount, read a second time
    return facts, pays_early


def returns(facts: dict, pays_out_early) -> dict | None:
    needed = ("instalment", "frequency", "paying_years", "term_years")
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
    """Cut a long turn into sentences. Each gets its likely time in the recording, with a second to spare on both sides."""
    texts = pieces(line["text"], SHORTEST_LINE, 300)
    start, end = line.get("start"), line.get("end")
    if len(texts) < 2 or start is None or end is None:
        return [(line, text) for text in texts]
    parts, total, before = [], sum(map(len, texts)), 0
    for text in texts:
        first = start + (end - start) * before / total
        before += len(text)
        last = start + (end - start) * before / total
        parts.append(({**line, "start": round(max(start, first - 1), 2), "end": round(min(end, last + 1), 2)}, text))
    return parts


def _same_figures(original: str, english: str) -> bool:
    """The model has turned 10,00,000 into 10,000,000. Amounts in figures must survive the translation."""
    return {x for x in numbers(original) if x >= 1000} <= numbers(english)


def _find_promises(ask, lines: list[dict], source: str) -> list[dict]:
    parts = dict(enumerate((part for line in lines for part in _split_line(line)), 1))
    kind = "a recording of the sale" if source == "recording" else "the buyer's own retelling"

    def look(first):
        last = min(first + LINES_AT_ONCE - 1, len(parts))
        shown = {}
        for i in range(max(1, first - LINES_BEFORE), last + 1):
            speaker = parts[i][0].get("speaker")  # a retelling has none, and a made-up label ends up in the translation
            shown[i] = f"{speaker}: {parts[i][1]}" if speaker else parts[i][1]
        question = f"This is part of {kind}. Report on lines {first} to {last}.\n\n{_numbered(shown)}"
        found = {}
        # Three readings, because one alone now and then overlooks a promise. The later checks weigh each promise anyway.
        replies = [ask(f"promises:{first}:{reading}", prompts.FIND_PROMISES, question, prompts.LINES_SCHEMA) for reading in (1, 2, 3)]
        if not any(replies):
            raise CannotCheck("Sarvam's answer could not be read.")
        for reply in filter(None, replies):
            for item in {x["line"]: x for x in reply["lines"]}.values():
                if item["line"] not in range(first, last + 1):
                    continue  # invented
                # The model sometimes calls the seller's answer to a question a question.
                claim = item["kind"] == "claim" or (item["kind"] == "question" and "?" not in parts[item["line"]][1])
                if not claim or (item["who"] != "seller" and source != "retelling"):
                    continue
                kept = found.setdefault(item["line"], {**item, "readings": 0})
                kept["readings"] += 1
                if not _same_figures(parts[item["line"]][1], kept["english"]):
                    kept["english"] = item["english"]
                if item["check"] == "payment_years":
                    kept["check"] = "payment_years"
                if item["firm"] == "yes":
                    kept["firm"] = "yes"
                if kept["said_paying_years"] != item["said_paying_years"]:
                    kept["said_paying_years"] = None
        for item in found.values():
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


def _judge(ask, promises, clauses, facts, sums, all_pages_read) -> list[dict]:
    policy = _numbered({i: x["quote"] for i, x in clauses.items()})

    def chosen_from(found):
        # The model sometimes lists the whole policy; then only its best passage means anything.
        listed = found["passages"] if len(found["passages"]) <= 8 else []
        return [i for i in dict.fromkeys([found["best"], *listed]) if i in clauses]

    def is_promise(promise):
        reply = ask(f"is_promise:{promise['id']}", prompts.IS_PROMISE, _brief(promise), prompts.IS_PROMISE_SCHEMA, think=True)
        return bool(reply) and reply["promise"] == "yes"

    def compare(promise):
        """The model reads the policy once or twice. We return a verdict and clause that a second reader confirmed."""
        # The policy comes first so that Sarvam can reuse it between questions.
        question = f"Policy:\n{policy}{sums}\n\nPromise:\n{_brief(promise)}"
        doubtful, unread, disputed, seen = False, False, False, None
        for reading in (1, 2):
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
            seen = seen or clauses[chosen[0]]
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
            wanted = {"agrees": "supports", "differs": "contradicts"}[found["verdict"]]
            if second.get("relation") == wanted and second.get("passage") in chosen:
                if found["verdict"] == "differs" and doubtful:
                    break  # an earlier reading saw it another way
                return found["verdict"], clauses[second["passage"]]
            disputed = True  # it found the subject, so the promise cannot be missing
            if found["verdict"] == "agrees" or second.get("relation") != "neither":
                doubtful = True
        if doubtful or unread or not all_pages_read:
            return "not_sure", seen
        # Both readings found nothing on the subject. A slower reader must say the same before we call it missing.
        again = ask(f"recheck:{promise['id']}", prompts.RECHECK_MISSING, question, prompts.RECHECK_SCHEMA, think=True) or {}
        if again.get("found") == "no" and not is_promise(promise):
            return None, None
        if again.get("found") == "no" and not disputed:
            return "missing", None
        return "not_sure", clauses.get(again.get("passage")) or seen

    def judge(promise):
        years, said = facts.get("paying_years"), promise["said_paying_years"]
        finding = {"promise": promise, "check": promise["check"]}
        if promise["check"] == "payment_years" and said is not None and years:
            # Two verified numbers: compare them in code, without the model.
            verdict, clause = "agrees" if said == years["value"] else "differs", years["clause"]
            finding["policy_years"] = int(years["value"])
        else:
            verdict, clause = compare(promise)
            if verdict == "differs" and said and years and said != years["value"] and years["value"] in numbers(clause["quote"]):
                # The model filed it under another heading, but the dispute is about the payment years.
                finding |= {"check": "payment_years", "policy_years": int(years["value"])}
        # "It may be more" is a hope. Nobody can be held to it.
        if promise["firm"] == "no" and verdict in ("differs", "missing"):
            verdict = "not_sure"
        return finding | {"verdict": verdict, "clause": clause}

    return [finding for finding in _each(judge, promises) if finding["verdict"]]


def _add_telugu(ask, findings) -> None:
    """Put a Telugu translation beside each clause we show. Without every figure of the original, it is left out."""
    shown = {f["clause"]["quote"]: f["clause"] for f in findings if f["clause"]}

    def translate(item):
        number, quote = item
        reply = ask(f"telugu:{number}", prompts.IN_TELUGU, quote, prompts.TELUGU_SCHEMA) or {}
        text = (reply.get("telugu") or "").strip()
        return text if numbers(quote) <= numbers(text) else None

    texts = dict(zip(shown, _each(translate, enumerate(shown, 1)), strict=True))
    for finding in findings:
        if finding["clause"]:
            finding["clause"] = {**finding["clause"], "telugu": texts[finding["clause"]["quote"]]}


def _rank(finding):
    kind = "missing" if finding["verdict"] == "missing" else finding["check"]
    return VERDICT_ORDER[finding["verdict"]], ORDER.index(kind)


def run(ask, lines: list[dict], pages: list[dict], source: str, received: date | None, today: date) -> dict:
    """ask(name, system, user, schema, think=False) is the only way to reach a model. It gives None if the reply is unusable."""
    good_pages = [p for p in pages if p["ok"]]
    if not good_pages:
        raise CannotCheck("Sarvam could not read this policy.")
    all_pages_read = len(good_pages) == len(pages)
    clauses = _clauses(good_pages)
    facts, pays_early = _read_facts(ask, clauses)
    returned = returns(facts, pays_early)
    promises = _find_promises(ask, lines, source)
    findings = _judge(ask, promises, clauses, facts, _worked_out(facts, returned), all_pages_read) if promises else []
    findings.sort(key=_rank)
    _add_telugu(ask, findings)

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
        "deadline": deadline,
        "pages_total": len(pages),
        "pages_read": len(good_pages),
    }
