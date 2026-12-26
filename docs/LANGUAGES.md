# Languages

The app's own wording was written by Claude. **No native speaker has checked nine of the ten languages yet**, and the Telugu still needs a full read. Every sentence, beside its English, is here: [Telugu](languages/te.md), [Hindi](languages/hi.md), [Tamil](languages/ta.md), [Kannada](languages/kn.md), [Malayalam](languages/ml.md), [Marathi](languages/mr.md), [Bengali](languages/bn.md), [Gujarati](languages/gu.md), [Punjabi](languages/pa.md), [Odia](languages/or.md).

## What has been tested

Each language has its own made-up sales call, read by two Bulbul voices. Saaras v4 heard it, Sarvam 105B checked it against the sample policy, and Bulbul v4 Flash read the result aloud. The app plays that same call as its sample.

| Language | Voice for the result | Five promises in its call | Honest agent, three true statements |
| --- | --- | --- | --- |
| Telugu | kavitha_te_conversation | all right | not accused |
| Hindi | ritu_hi_conversation | all right | not accused |
| Tamil | gokul_ta_narration | all right | not accused |
| Kannada | chaitra_kn_conversation | all right | not accused, one "not sure" |
| Malayalam | anagha_ml_companion | all right | not accused |
| Marathi | ishita_mr_conversational | all right | not accused |
| Bengali | roopa_bn_conversational | all right on the second run, two "not sure" on the first | not accused |
| Gujarati | pooja_gu_conversational | all right | not accused |
| Punjabi | harpreet_pa_narration | all right | not accused |
| Odia | snigdha_or_customer | all right | not accused, after a fix (see the build log) |

Answers vary a little from run to run, so the samples are clean runs that we chose. No real two-person call has been tested in any language.

One thing we removed: a list of insurance words to listen for. With it, Saaras v4 heard "premium, lock-in, bonus, life cover" in a Punjabi greeting that never said them, and wrote "policy" for "savings plan" in Hindi, Marathi and Bengali. Without it, the greetings came out right.

## How a translation is checked

Clauses and promises are shown in the visitor's language under the original words. In our tests, quick translations turned "on death" into "if murdered", and 10 lakh into 20 lakh. So now:

1. Sarvam 105B translates. If that fails a check, Sarvam Translate tries a clause, and then 105B again with time to think.
2. Our code checks the script and every figure.
3. A second, slower reader translates it back and compares the facts.

If nothing passes, only the original is shown.

## Add a language

Copy `static/lang/hi.js`, add its sentences to `app/words.py`, and its name, script, voice and number words where `"or"` stands in `app/` and `static/app.js`. Then `python -m evals.record <code>` makes its sample, and `python -m evals.wording` writes the page to check.
