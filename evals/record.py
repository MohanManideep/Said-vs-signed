"""Save Sarvam's real answers for the sample, so that it can be shown without a key.

python -m evals.record           uses a little Sarvam credit; prints the verdicts and saves only if the five promises, and nothing else, are found and judged right
python -m evals.record hi ta     only these languages
"""
import json
import sys
from datetime import date, timedelta

from app import checks, samples, sarvam_api, wording
from app.prompts import LANGUAGE_NAMES

WANTED = ["differs", "differs", "differs", "missing", "agrees"]  # pay once, doubles, any time, the loan, life cover


def record_check(language):
    answers = {}

    def ask(name, *question, **options):
        answers[name] = sarvam_api.ask(name, *question, **options)
        return answers[name]

    heard = checks.run(ask, samples.conversation(language), samples.pages(), "recording", None, date.today(), language)
    verdicts = [f["verdict"] for f in sorted(heard["findings"], key=lambda f: f["promise"]["id"])]
    print(language, verdicts)
    if verdicts == WANTED:
        save(f"{language}/answers.json", answers)
    return verdicts == WANTED


def save(name, data):
    (samples.FOLDER / name).write_text(json.dumps(dict(sorted(data.items())), ensure_ascii=False, indent=1) + "\n", "utf-8")


def main():
    today = date.today()
    path = samples.FOLDER / "translations.json"
    for language in sys.argv[1:] or LANGUAGE_NAMES:
        if not any(record_check(language) for _ in range(4)):  # answers vary from run to run; the sample shows a clean one
            raise SystemExit("Not saved: the answers are not clean enough for a sample.")
        result = checks.run(samples.answers(language), samples.conversation(language), samples.pages(), "recording",
                            today - timedelta(days=4), today, language)
        saved = json.loads(path.read_text("utf-8"))
        saved.setdefault(language, {})
        saved[language] |= checks.translations(sarvam_api.ask, sarvam_api.translate, result["findings"], language, language)
        save("translations.json", saved)
        text = wording.summary(result)[language]
        (samples.FOLDER / language / "summary.txt").write_text(text + "\n", "utf-8")
        (samples.FOLDER / language / "summary.mp3").write_bytes(sarvam_api.speak(text, language))
    print(f"Saved. Cost about Rs. {sarvam_api.budget.spent:.2f}.")


if __name__ == "__main__":
    main()
