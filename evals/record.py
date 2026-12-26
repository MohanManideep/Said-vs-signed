"""Save Sarvam's real answers for the sample, so that it can be shown without a key.

python -m evals.record        uses a little Sarvam credit; prints the verdicts and saves only if the five promises, and nothing else, are found and judged right
"""
import json
from datetime import date, timedelta

from app import checks, samples, sarvam_api, wording

WANTED = ["differs", "differs", "differs", "missing", "agrees"]  # pay once, doubles, any time, the loan, life cover


def main():
    answers = {}

    def ask(name, *question, **options):
        answers[name] = sarvam_api.ask(name, *question, **options)
        return answers[name]

    today = date.today()
    heard = checks.run(ask, samples.conversation(), samples.pages(), "recording", None, today)
    verdicts = [f["verdict"] for f in sorted(heard["findings"], key=lambda f: f["promise"]["id"])]
    print(verdicts)
    if verdicts != WANTED:
        raise SystemExit("Not saved: the answers are not clean enough for a sample.")
    path = samples.FOLDER / "recorded_answers.json"
    path.write_text(json.dumps(dict(sorted(answers.items())), ensure_ascii=False, indent=1) + "\n", "utf-8")
    result = checks.run(samples.ask, samples.conversation(), samples.pages(), "recording", today - timedelta(days=4), today)
    text = wording.summary(result)["te"]
    (samples.FOLDER / "recorded_voice.txt").write_text(text + "\n", "utf-8")
    (samples.FOLDER / "recorded_voice.mp3").write_bytes(sarvam_api.speak(text))
    print(f"Saved {len(answers)} answers.")


if __name__ == "__main__":
    main()
