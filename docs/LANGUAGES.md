# Languages

The app's own wording was written by Claude. **No native speaker has checked the Hindi, Tamil or Kannada yet**, and the Telugu still needs a full read. Every sentence, beside its English, is here: [Telugu](languages/te.md), [Hindi](languages/hi.md), [Tamil](languages/ta.md), [Kannada](languages/kn.md).

## What has been tested

Each language has its own made-up sales call, read by two Bulbul voices. Saaras v4 heard it, Sarvam 105B checked it against the sample policy, and Bulbul v4 Flash read the result aloud. The app plays that same call as its sample.

| Language | Voice for the result | Five promises in its call | Honest agent, three true statements |
| --- | --- | --- | --- |
| Telugu | kavitha_te_conversation | all right | not accused |
| Hindi | ritu_hi_conversation | all right | not accused |
| Tamil | gokul_ta_narration | all right | not accused |
| Kannada | chaitra_kn_conversation | all right | not accused, one "not sure" |

Answers vary a little from run to run, so the samples are clean runs that we chose. No real two-person call has been tested in any language.

## How a translation is checked

Clauses and promises are shown in the visitor's language under the original words. In our tests, quick translations turned "on death" into "if murdered", and 10 lakh into 20 lakh. So now:

1. Sarvam 105B translates. If that fails a check, Sarvam Translate tries a clause, and then 105B again with time to think.
2. Our code checks the script and every figure.
3. A second, slower reader translates it back and compares the facts.

If nothing passes, only the original is shown.

## Add a language

Copy `static/lang/hi.js`, add its sentences to `app/words.py`, and its name, script, voice and number words where `"kn"` stands in `app/` and `static/app.js`. Then `python -m evals.record <code>` makes its sample, and `python -m evals.wording` writes the page to check.
