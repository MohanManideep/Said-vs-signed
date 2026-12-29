# Said vs Signed

**The agent said one thing. The policy you signed says another. Hear both, side by side, in ten Indian languages.**

**[Open the app](https://said-vs-signed-ws6o.onrender.com)** · **[Watch the 90-second demo](docs/media/demo.mp4)**

**Try it in ten seconds:** tap a promise that agents often make, or type or say your own, and a sample policy answers. No files needed. The language menu and the English button are at the top.

[![Three phone screens: the start page; pay once against pay for 10 years, ₹10,00,000 in all; and the same result in Hindi](docs/media/screens.png)](https://said-vs-signed-ws6o.onrender.com)

## Why

Agents sell in the buyer's own language. The policy arrives in English. Life insurers received [26,667 mis-selling complaints in 2024-25](https://www.business-standard.com/finance/insurance/misselling-grievances-against-life-insurers-up-14-in-fy25-says-irdai-126010101087_1.html), 14.3% more than the year before. A buyer can cancel for a refund only in the first weeks, so the difference has to be found early.

## What it does

- Takes a recording of the sale, your own retelling, or typed words, and the policy as a PDF or photos of the pages.
- Shows you the pages first. You can reorder or remove them, and black out your name and numbers before anything leaves your phone.
- Puts each promise beside the clause that agrees with it or differs from it, marked on the policy page and translated into your language.
- Works out the real yearly return and the days left to cancel, and drafts the cancellation letter.
- Puts everything in one PDF for the company: every promise and when it was made, the clauses, the money, your letter, and the policy pages with the clauses marked.
- Puts the promises, the money and a copy of the letter in your own language too, so that you know what you send.
- Reads the result aloud, and shares it with your family.
- Works in Telugu, Hindi, Tamil, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi and Odia, and in English. Each has its own sample call.

## What makes it different

- **It hears the sale.** Each promise plays from the moment in the call when the agent said it.
- **It counts the money.** "Your money doubles" becomes "only ₹12,00,000 is guaranteed", about 1.2% a year on the sample policy.
- **It is careful.** The model only points at numbered lines, our code decides, and a second reader must agree. Doubt is shown as "not sure".
- **We publish the scores,** including the first-try ones, below.

Built for the Sarvam Year-End Hackathon, Save More Money track.

| Sarvam product | What it does here |
|---|---|
| Saaras v4 | Turns the call into text, with speakers and times |
| Document AI Parse | Reads the policy and says where each passage stands on the page |
| Sarvam 105B | Finds the promises, compares each with the policy, translates, and checks the translations |
| Sarvam Prism | Second reader: says in under a second whether the clause keeps or breaks the promise, and how sure it is. When it is unsure, Sarvam 105B thinks it over |
| Sarvam Translate | Translates a clause when the first translation fails our check |
| Bulbul v4 Flash | Reads the result aloud, in ten Indian languages and English |

## Status

The app works from start to finish on real Sarvam models: a recorded call and a PDF go in, and the comparison comes out. Our calls are made up and read by Bulbul voices. No recording of two real people has been tested yet.

On one real document, a blank 17-page LIC Jeevan Labh policy, seven typed Telugu promises gave 6 right, 1 "not sure" and 0 wrong in 67 seconds.

| Last full run, 29 December 2026 | Result |
|---|---|
| Promises judged right by Sarvam 105B and Prism (35 made-up sales talks in ten languages and English, three policies and two variants) | 134 of 140 |
| Shown as "not sure" | 6 |
| Wrong, overlooked, or an honest agent accused | 0 |
| Sample policy read by Document AI | all 6 pages, tables included |
| Three of those pages as tilted, blurred photos (simulated) | every word right |

These cases were used to tune the prompts, so expect lower scores on new material. On their first try, before any change, the three newest talks scored 23 of 30 over two runs: 3 not sure, 3 overlooked, 1 wrong, and no honest agent accused. Answers also vary from run to run: a full run a few hours earlier gave 138 right and 2 not sure. The sample inside the app is a call read by two Bulbul voices. It replays what Saaras v4 and Sarvam 105B really answered, and says so on screen. See [BUILDLOG.md](BUILDLOG.md) for what was made when.

## How it works

1. **Saaras v4** turns the call into text with speakers and times.
2. **Document AI Parse** reads the policy, page by page.
3. You correct any wrong words.
4. **Sarvam 105B** lists the promises, finds the clause for each, and reads the policy's figures.
5. Our own code decides what to show:
   - The model never writes a quote. We number the lines and policy passages, it answers with numbers, and we show the original words.
   - A figure is used only if the number is in its passage and two readings agree.
   - Payment years are compared as numbers, whatever the model said.
   - Any other match or mismatch needs a second reader who does not see the first verdict. **Sarvam Prism** answers if it is at least 0.5 sure on its own scale from 0 to 1. Otherwise Sarvam 105B takes its time.
   - "Not in the policy" needs three searches, and every page read.
   - A promise about taking money out is broken only by a clause about that. A clause on what is paid at maturity is not enough.
   - "It may be more" is a hope, so it never counts against the agent.
   - Anything else is shown as "not sure".
6. **Sarvam 105B** and **Sarvam Translate** put the clauses into your language. A translation is shown only if it keeps every figure and a second reader finds the same facts. More in [docs/LANGUAGES.md](docs/LANGUAGES.md).
7. **Bulbul v4 Flash** reads the summary aloud.

The buyer sees quotes, translations of quotes, and fixed sentences. Free text from a model is never shown.

## Privacy

- Black boxes that you draw over a page are painted into the picture on your device. The words under them are never sent. Everything else on the pages, and the recording, is sent.
- Our server saves no files. A result stays in memory for an hour at most, or until the server restarts. There are no accounts and no database.
- Sarvam's models read the files. Under [Sarvam's privacy policy](https://www.sarvam.ai/privacy-policy) it may keep copies for a time and may use them to improve its models, unless the owner of the account opts out. The app says so beside the upload.
- The sample policy, company and conversation are invented.
- For developers: `SVS_CACHE_DIR` stores Sarvam's replies on disk to save credit. Do not set it on a public server.

## Run it

Needs Python 3.11 or later.

```bash
python -m venv venv && . venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app
```

Open http://127.0.0.1:8000 and try the sample. To check your own files, copy `.env.example` to `.env`, add your Sarvam key, then run `set -a; . ./.env; set +a` before starting the app.

Tests: `pip install -r requirements-dev.txt && pytest`

## Measure it

`python -m evals.run` scores the checker on made-up sales talks, including an honest agent who should not be accused of anything. It uses Sarvam credit. Add `--policy` or `--audio call.mp3` to test reading and listening too.

## Put it online

`render.yaml` sets the app up on [Render](https://render.com)'s free plan. The steps are in [docs/HOSTING.md](docs/HOSTING.md). The `Dockerfile` works on any other host with HTTPS, which browsers need for the microphone. Run a single instance, because results are kept in memory.

The Sarvam key stays on the server. These settings go under the host's environment variables. The limits protect the credit, and all start again at midnight in India:

- `SVS_DAILY_RUPEES` (100): paid work stops when the day's estimated cost reaches this. A typed promise costs about ₹0.05 to ₹0.10, and a 17-page policy with seven promises about ₹13.
- `SVS_SUPPORT` (empty): a public email address or link for the help section. Without it, the section links to this repository's issues.
- `LIMITS` in `app/main.py`: the most files, checks, tries and voice summaries a day, for one visitor and for everyone.

The counts live in memory, so a restart also resets them. The unchanged sample uses saved answers and costs nothing.

## Limits

- Claude wrote the wording in every language. A native speaker has not checked them yet. See [docs/LANGUAGES.md](docs/LANGUAGES.md).
- Life insurance savings policies only, up to 100 pages. Recordings up to 20 minutes.
- No return is shown for money-back or income policies.
- There is no login. A few determined visitors could use up the daily limit.
- It can make mistakes. It is not legal or financial advice.

## Other people's work

PDF.js (Apache 2.0) draws the policy pages. Its licences are in `static/pdfjs`. The Anek fonts and Tiro Telugu are under the SIL Open Font License. The licences are in `static/fonts`.
