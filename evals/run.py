"""Score the promise checker on made-up cases. This uses Sarvam credit.

python -m evals.run                      check the matching (Sarvam 105B)
python -m evals.run --prepared           try this script without Sarvam, on the sample only
python -m evals.run --policy             also read samples/policy.pdf (Document AI)
python -m evals.run --audio call.mp3     also transcribe a recording of samples/agent_script.md
"""
import argparse
import difflib
import sys
from datetime import date
from pathlib import Path

from app import checks, samples, sarvam_api
from app.text import normalise

from .cases import CASES, script

ACCUSE = {"differs", "missing"}


def score(case, ask):
    result = checks.run(ask, case["lines"], case["pages"], case["source"], None, date.today(), case.get("spoken", "te"))
    got = {}
    for finding in result["findings"]:
        got.setdefault(finding["promise"]["line"], set()).add(finding["verdict"])
    counts = {"right": 0, "unsure": 0, "not found": 0, "wrong": 0, "false accusation": 0}
    for line, wanted in case["expect"].items():
        verdicts = got.pop(line, set())
        if not verdicts:
            kind = "not found"
        elif verdicts & ACCUSE and not wanted & ACCUSE:
            kind = "false accusation"
        elif verdicts & wanted:
            kind = "right"
        elif "not_sure" in verdicts:
            kind = "unsure"
        else:
            kind = "wrong"
        counts[kind] += 1
        print(f"  {line}: wanted {'/'.join(wanted)}, got {'/'.join(sorted(verdicts)) or 'nothing'} -> {kind}")
    for line, verdicts in got.items():
        if verdicts & ACCUSE:
            counts["false accusation"] += 1
            print(f"  {line}: unexpected {'/'.join(sorted(verdicts))} -> false accusation")
    return counts


def similarity(a, b):
    return difflib.SequenceMatcher(None, normalise(a).split(), normalise(b).split(), autojunk=False).ratio()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepared", action="store_true")
    parser.add_argument("--policy", action="store_true")
    parser.add_argument("--audio", type=Path)
    options = parser.parse_args()
    if not options.prepared and not sarvam_api.has_key():
        sys.exit("Set SARVAM_API_KEY first, or use --prepared.")
    if options.policy:
        pages = sarvam_api.read_policy((samples.FOLDER / "policy.pdf").read_bytes())
        for got, real in zip(pages, samples.pages(), strict=True):
            print(f"Policy page {got['page']}: read={got['ok']}, words matching {similarity(checks.page_text(got), checks.page_text(real)):.0%}")
    if options.audio:
        heard = sarvam_api.transcribe(options.audio.read_bytes(), options.audio.suffix.lower(), 2)
        wanted = " ".join(x["text"] for x in script())
        for line in heard:
            print(f"  [{line['speaker']}] {line['start']}-{line['end']}: {line['text']}")
        print(f"Words matching the script: {similarity(' '.join(x['text'] for x in heard), wanted):.0%}")
    total = {}
    for case in CASES[:1] if options.prepared else CASES:
        print(case["name"])
        for kind, count in score(case, samples.answers() if options.prepared else sarvam_api.ask).items():
            total[kind] = total.get(kind, 0) + count
    print("Total:", ", ".join(f"{count} {kind}" for kind, count in total.items()))
    sys.exit(1 if total["false accusation"] else 0)


if __name__ == "__main__":
    main()
