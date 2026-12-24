"""Decide what we can safely tell the buyer.

The model proposes promises, clauses and verdicts. This module accepts a
finding only when its quotes really exist in the sources, and falls back to
"not_sure" whenever something does not hold up.
"""
import json
from datetime import date

from . import money, prompts
from .text import contains, numbers, plain

ORDER = ["missing", "payment_years", "return", "guaranteed", "lock_in", "exit_loss", "other"]
VERDICT_ORDER = {"missing": 0, "differs": 0, "not_sure": 1, "agrees": 2}
MAX_POLICY_CHARS = 250_000


class CannotCheck(ValueError):
    pass


def page_text(page: dict) -> str:
    return "\n".join(plain(block["text"]) for block in page["blocks"])


def _policy_for_model(pages: list[dict]) -> str:
    text = "\n\n".join(f"[Page {p['page']}]\n{page_text(p)}" for p in pages)
    if len(text) > MAX_POLICY_CHARS:
        raise CannotCheck("This policy is too long to check in one go.")
    return text


def _clause_ok(pages: dict[int, dict], page, quote) -> bool:
    return bool(quote) and page in pages and contains(page_text(pages[page]), quote)


def _clause(pages: dict[int, dict], page, quote) -> dict | None:
    """The clause with its place on the page, or None if it is not really there."""
    if not _clause_ok(pages, page, quote):
        return None
    box = next((b["box"] for b in pages[page]["blocks"] if contains(b["text"], quote)), None)
    return {"page": page, "quote": quote, "box": box}


def verified_facts(raw: dict, pages: dict[int, dict]) -> dict:
    """Keep a figure only if its quote is on that page and contains the number."""
    facts = {}
    for name in prompts.FACT_NAMES:
        fact = raw.get(name) or {}
        value = fact.get("value")
        if value is not None and _clause_ok(pages, fact.get("page"), fact.get("quote")):
            if float(value) in numbers(fact["quote"]):
                facts[name] = {"value": value, "page": fact["page"], "quote": fact["quote"]}
    frequency = raw.get("frequency") or {}
    if frequency.get("value") in prompts.FREQUENCIES and _clause_ok(pages, frequency.get("page"), frequency.get("quote")):
        facts["frequency"] = {k: frequency[k] for k in ("value", "page", "quote")}
    return facts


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


def _find_promises(ask, lines: list[dict], source: str) -> list[dict]:
    script = "\n".join(json.dumps({"id": x["id"], "speaker": x.get("speaker"), "text": x["text"]}, ensure_ascii=False) for x in lines)
    kind = "a recording of the sale" if source == "recording" else "the buyer's own retelling"
    raw = ask("promises", prompts.FIND_PROMISES, f"This is {kind}.\n\n{script}", prompts.PROMISES_SCHEMA)
    by_id = {x["id"]: x for x in lines}
    promises = []
    for item in raw["promises"]:
        line = by_id.get(item["line"])
        # A promise we cannot point to is dropped: it may be invented.
        if line and contains(line["text"], item["quote"]):
            promises.append({**item, "id": len(promises) + 1, "start": line.get("start"), "end": line.get("end")})
    return promises


def _brief(promises):
    return json.dumps([{"promise": p["id"], "quote": p["quote"], "english": p["english"]} for p in promises], ensure_ascii=False)


def _judge(ask, promises, page_list, facts, all_pages_read) -> list[dict]:
    pages = {p["page"]: p for p in page_list}
    policy = _policy_for_model(page_list)

    def match(name, system, wanted):
        raw = ask(name, system, f"Promises:\n{_brief(wanted)}\n\nPolicy:\n{policy}", prompts.MATCHES_SCHEMA)
        return {m["promise"]: m for m in raw["matches"]}

    matches = match("matches", prompts.MATCH, promises)
    absent = [p for p in promises if matches.get(p["id"], {}).get("verdict") == "not_found"]
    rechecked = match("recheck", prompts.RECHECK_MISSING, absent) if absent and all_pages_read else {}

    findings, contested = [], []
    for promise in promises:
        found = matches.get(promise["id"], {})
        verdict, clause = "not_sure", None
        if found.get("verdict") == "not_found":
            again = rechecked.get(promise["id"], {})
            if again.get("verdict") == "not_found":
                verdict = "missing"
            else:
                clause = _clause(pages, again.get("page"), again.get("quote"))
        else:
            clause = _clause(pages, found.get("page"), found.get("quote"))
            if clause and found["verdict"] in ("agrees", "differs"):
                verdict = found["verdict"]

        finding = {"promise": promise, "check": promise["check"], "verdict": verdict, "clause": clause}
        years, said = facts.get("paying_years"), promise["said_paying_years"]
        if promise["check"] == "payment_years" and said is not None and years:
            # Two verified numbers: compare them in code, whatever the model said.
            finding["verdict"] = "agrees" if said == years["value"] else "differs"
            finding["clause"] = _clause(pages, years["page"], years["quote"])
            finding["policy_years"] = int(years["value"])
        elif verdict == "differs":
            contested.append(finding)
        findings.append(finding)

    if contested:
        pairs = json.dumps(
            [{"promise": f["promise"]["id"], "said": f["promise"]["quote"], "said_english": f["promise"]["english"], "policy": f["clause"]["quote"]} for f in contested],
            ensure_ascii=False,
        )
        raw = ask("second_look", prompts.SECOND_LOOK, pairs, prompts.SECOND_LOOK_SCHEMA)
        answers = {a["promise"]: a["contradicts"] for a in raw["answers"]}
        for finding in contested:
            if answers.get(finding["promise"]["id"]) != "yes":
                finding["verdict"] = "not_sure"
    return findings


def _rank(finding):
    kind = "missing" if finding["verdict"] == "missing" else finding["check"]
    return VERDICT_ORDER[finding["verdict"]], ORDER.index(kind)


def run(ask, lines: list[dict], pages: list[dict], source: str, received: date | None, today: date) -> dict:
    """ask(name, system, user, schema) -> dict is the only way to reach a model."""
    good_pages = [p for p in pages if p["ok"]]
    if not good_pages:
        raise CannotCheck("Sarvam could not read this policy.")
    all_pages_read = len(good_pages) == len(pages)
    raw_facts = ask("facts", prompts.READ_FACTS, _policy_for_model(good_pages), prompts.FACTS_SCHEMA)
    facts = verified_facts(raw_facts, {p["page"]: p for p in good_pages})
    promises = _find_promises(ask, lines, source)
    findings = _judge(ask, promises, good_pages, facts, all_pages_read) if promises else []

    free_look = facts.get("free_look_days")
    deadline = None
    if free_look:
        deadline = {"window_days": int(free_look["value"]), "page": free_look["page"], "quote": free_look["quote"]}
        if received:
            deadline |= money.cancel_by(received, int(free_look["value"]), today)
    return {
        "source": source,
        "findings": sorted(findings, key=_rank),
        "returns": returns(facts, raw_facts.get("pays_out_before_maturity")),
        "deadline": deadline,
        "pages_total": len(pages),
        "pages_read": len(good_pages),
    }
