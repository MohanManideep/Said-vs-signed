"""Save Sarvam's real answers for the sample, so that it can be shown without a key.

python -m evals.record        uses a little Sarvam credit; prints the score and saves only if the five promises, and nothing else, are found and judged right
"""
import json
from datetime import date, timedelta

from app import checks, samples, sarvam_api, wording

from .cases import CASES
from .run import score


def main():
    answers = {}

    def ask(name, *question, **options):
        answers[name] = sarvam_api.ask(name, *question, **options)
        return answers[name]

    counts = score(CASES[0], ask)
    wanted = len(CASES[0]["expect"])
    judged = len({name.split(":")[1] for name in answers if name.startswith("match:")})
    if counts["right"] != wanted or sum(counts.values()) != wanted or judged not in (wanted - 1, wanted):  # one may be compared in code
        raise SystemExit("Not saved: the answers are not clean enough for a sample.")
    path = samples.FOLDER / "recorded_answers.json"
    path.write_text(json.dumps(dict(sorted(answers.items())), ensure_ascii=False, indent=1) + "\n", "utf-8")
    today = date.today()
    result = checks.run(samples.ask, samples.conversation(), samples.pages(), "recording", today - timedelta(days=4), today)
    text = wording.summary(result)["te"]
    (samples.FOLDER / "recorded_voice.txt").write_text(text + "\n", "utf-8")
    (samples.FOLDER / "recorded_voice.mp3").write_bytes(sarvam_api.speak(text))
    print(f"Saved {len(answers)} answers.")


if __name__ == "__main__":
    main()
