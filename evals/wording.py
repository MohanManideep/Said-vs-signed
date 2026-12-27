"""Write docs/languages/<code>.md: every sentence of the app beside its English, for a native speaker to check.

python -m evals.wording          needs Node.js to read static/lang
"""
import json
import subprocess  # nosec B404: runs only the fixed command below
from pathlib import Path

from app.prompts import LANGUAGE_NAMES
from app.words import WORDS

ROOT = Path(__file__).parent.parent
_READ = """
const show = (name, x) => typeof x !== "function" ? x : x(...(x.length === 1 && name.match(/until/) ? ["[date]"] : x.length === 1 ? [5] : ["[1]", "[2]", "[3]"].slice(0, x.length)));
const found = {};
for (const code of process.argv.slice(1)) {
  const { text, errors = {} } = await import(`./static/lang/${code}.js`);
  const lines = Object.entries(text).flatMap(([k, v]) => typeof v === "object" ? Object.entries(v).map(([i, x]) => [`${k}${i}`, x]) : [[k, show(k, v)]]);
  found[code] = { text: Object.fromEntries(lines), errors };
}
console.log(JSON.stringify(found));
"""


def main():
    codes = ["en", *LANGUAGE_NAMES]
    done = subprocess.run(["node", "--input-type=module", "-e", _READ, *codes], cwd=ROOT, capture_output=True, text=True, check=True)  # nosec
    screens = json.loads(done.stdout)
    folder = ROOT / "docs" / "languages"
    for code, name in LANGUAGE_NAMES.items():
        def table(title, rows):
            return [f"\n## {title}\n", f"| English | {name} |", "| --- | --- |", *(f"| {a} | {b} |" for a, b in rows)]
        page = [f"# {name}: every sentence in the app\n",
                "Claude wrote this wording. Please mark anything that sounds wrong or unnatural. Made by `python -m evals.wording`; "
                f"to change a sentence, edit `static/lang/{code}.js` or `app/words.py`."]
        page += table("Results and the spoken summary", [(WORDS["en"][key], text) for key, text in WORDS[code].items()])
        page += table("Screens", [(english, screens[code]["text"][key]) for key, english in screens["en"]["text"].items()])
        page += table("Error messages", screens[code]["errors"].items())
        (folder / f"{code}.md").write_text("\n".join(page) + "\n", "utf-8")


if __name__ == "__main__":
    main()
