# Build log

An honest record of what was made and when. Dates are in IST.

## 24 December 2026, before the hackathon kickoff

Written with Claude Code, before the 25 December start:

- Sample policy PDF, Telugu sample conversation and hand-written model answers
- Quote check, figure check, return calculator, cancellation deadline and letter
- Code for Saaras v4, Document AI, Sarvam 105B and Bulbul v4 Flash, not yet run against the real service
- Web app in Telugu and English, and automated tests
- Clause highlighted on the policy page, proposal form checklist and daily limit
- Labelled test cases, hosting files, and drafts of the demo script, posts and submission text
- Telugu error messages, a list of all Telugu text to check, and a tester sheet
- First security scans, with no open findings. Wren 5.0.0 checked the browser code but skipped the Python files, so bandit checked those. pip-audit checked the Python packages

The public hackathon pages we read do not say whether earlier code is allowed. To be confirmed with the organisers on Discord.

## 25 December 2026, first runs on real Sarvam models

Written with Claude Code. What we learned from Sarvam 105B, and what we changed:

- Asked about four promises at once, it answered for one. Now each promise is its own question.
- Its quotes were sometimes shortened or reworded. Now it answers with passage numbers, and our code looks up the words.
- It decided too fast. Now it lists the evidence before the verdict, and a slower second reader checks every match and mismatch.
- About a third of its readings of the policy figures came back empty. Asking for one line of notes first fixed that.
- It did not see that Rs. 12 lakh is not double Rs. 10 lakh. Now our code does the sums and gives them to the model.
- It called "a bonus could make it more" a broken promise. Hopes no longer count as promises.
- It translated 10,00,000 as 10,000,000. Now our code checks every amount in a translation, and shows the original words if one is wrong.
- We passed the free tier's limit on requests per minute. Now the app waits and tries again.

First score on the sample: 1 of 5 promises right, none wrong. Now: see the README. Document AI, Saaras v4 and Bulbul v4 Flash worked at the first try. The speech test used a call read by two Bulbul voices, so a call between real people is still to be tested.

Later the same day, after a run with 80 of 86 right:

- It sometimes overlooked a promise. Now it reads each part three times. One reading is enough to check a promise, but two must agree before we call it broken.
- It mixed up the bonus of an old policy with the bonus of this one. The question now says that they are different subjects.
- It could not confirm an amount that stood in another passage. Now it gets that passage too, and the figures we verified.
- Ready to go online: a daily limit in rupees, a limit per visitor, a 20-minute limit for recordings, and a setup file for Render.
- The unchanged sample now always uses saved answers and a saved voice, so it is free and quick for every visitor.
