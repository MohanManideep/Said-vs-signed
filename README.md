# Said vs Signed

**The agent said one thing. The policy you signed says another. See both, side by side, in your own language.**

Said vs Signed compares what an insurance agent promised with what the policy really says, while the buyer can still cancel.

**[Open the app](https://said-vs-signed-ws6o.onrender.com)** · **[Watch the demo (79 seconds)](docs/media/demo.mp4)** · [How it works](#how-it-works) · [Run it yourself](#getting-started)

[![The result on a computer: "Just pay 1 lakh rupees once" beside "pay for 10 years, ₹10,00,000 in all", with the clause from page 2 of the policy](docs/media/desktop.png)](https://said-vs-signed-ws6o.onrender.com)

> Built for the [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon) 2026, in the **Save More Money** track.

## Why

Agents sell in the buyer's own language. The policy arrives in English. Life insurers in India received [26,667 mis-selling complaints in 2024-25](https://www.business-standard.com/finance/insurance/misselling-grievances-against-life-insurers-up-14-in-fy25-says-irdai-126010101087_1.html), 14.3% more than the year before. A buyer can cancel for a refund only in the first weeks, so the difference has to be found early.

## Try it in ten seconds

Open the app and tap a promise that agents often make, or type one you heard. A sample policy answers, so you need no files. **Hear a sample call** shows a complete check.

## Features

- **Hear the promise.** Add a recording of the sale, say what you remember, or type it. Each promise in a recording plays from the moment it was made.
- **See the clause.** Each promise stands beside the clause that keeps or breaks it, marked on the policy page.
- **Know the real return.** "Your money will double" becomes "only ₹12,00,000 is guaranteed", about 1.2% a year on the sample policy.
- **Act in time.** The app counts the days left to cancel and drafts the cancellation letter.
- **Send one PDF.** Promises with their times, clauses, money, letter and marked policy pages, in English for the company and in your language for you.
- **Share it.** The result can be read aloud and sent to the family.
- **Eleven languages.** Telugu, Hindi, Tamil, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi, Odia and English, each with its own sample call.
- **Phone or computer.** It runs in the browser, with nothing to install.

It takes life insurance savings policies as a PDF or as photos, up to 100 pages, and recordings of up to 20 minutes.

![Three phone screens: the start page, a promise beside its clause, and the same result in Hindi](docs/media/screens.png)

## Built with Sarvam

[Sarvam AI](https://www.sarvam.ai) builds speech, language and document models for Indian languages. The whole check runs on six of its tools:

| Tool | What it does here | Why we use it |
|---|---|---|
| **Saaras v4** (speech to text) | Turns the call into text, with speakers and times | Agents mix their language with English words. It writes both down, and the times let every promise play from the call |
| **Document AI** (document reading) | Reads the policy, tables included | It also says where each passage stands, so the clause can be marked on the page |
| **Sarvam 105B** (large language model) | Finds the promises, compares each with the policy, and translates | It can match a Telugu promise with an English clause |
| **Sarvam Prism** (fast decisions) | Second reader: confirms or rejects each match, and says how sure it is | About 0.4 seconds an answer in our test, against 2.5 for 105B. When Prism is unsure, 105B decides |
| **Sarvam Translate** (translation) | Translates a clause when the first translation fails the check | It stays close to the wording of the policy |
| **Bulbul v4 Flash** (text to speech) | Reads the result aloud | One voice tool for all eleven languages |

The rest is Python with FastAPI, plain JavaScript without a framework, PDF.js and fpdf2.

## How it works

```mermaid
flowchart LR
  A[Call, voice or text] --> B[Saaras v4]
  C[Policy PDF or photos] --> D[Document AI]
  B --> E[You correct the words]
  E --> F[Sarvam 105B<br>finds promises and clauses]
  D --> F
  F --> G[Prism<br>second reader]
  G --> H[Rules in code<br>decide]
  H --> I[Result, letter, PDF]
  I --> J[Bulbul v4 Flash<br>reads it aloud]
```

Every answer has to be backed by the paper:

- **Quotes are real.** Lines and passages are numbered. The model answers with numbers, and the app shows the original words.
- **Figures are checked.** A figure counts only if it really stands in the passage named for it. The policy is read at least twice, and a disputed figure is left out unless three readings outvote one. The yearly return is worked out in code.
- **Payment years are compared as numbers,** in code.
- **Two readers must agree.** The second one does not see the first verdict.
- **"Not in the policy" needs three searches** and every page read.
- **Doubt is shown as doubt.** Anything that is not clear becomes "not sure".
- **Translations keep their figures.** One is shown only if every figure survives and a second reader finds the same facts.

### Results

| Full run, 29 December 2026 | |
|---|---|
| Promises judged correctly | 134 of 140 |
| Shown as "not sure" | 6 |
| Judged wrongly | 0 |

The run covers 35 made-up sales calls in all eleven languages. The same calls were used while building the checks, and answers vary a little from run to run. Repeat it with `python -m evals.run`. The history of the scores is in [BUILDLOG.md](BUILDLOG.md).

## Getting started

You need Python 3.12 or later. The sample works without a key.

```bash
git clone https://github.com/MohanManideep/Said-vs-signed.git
cd Said-vs-signed
python -m venv venv && . venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app
```

Open http://127.0.0.1:8000.

To check your own files, add a key from [Sarvam](https://dashboard.sarvam.ai):

```bash
cp .env.example .env            # then add your key as SARVAM_API_KEY
set -a; . ./.env; set +a
uvicorn app.main:app
```

### Settings

| Variable | Default | Meaning |
|---|---|---|
| `SARVAM_API_KEY` | | Needed for your own files. It stays on the server |
| `SVS_DAILY_RUPEES` | `100` | Paid work stops for the day at this estimated cost |
| `SVS_SUPPORT` | | Public email address or link for the help section |
| `SVS_CACHE_DIR` | | For development: keeps Sarvam's replies on disk. Do not set it on a public server |

### Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests use saved answers and cost nothing. `python -m evals.run` scores the checks on real Sarvam models and uses credit. Add `--policy` or `--audio call.mp3` to test reading and listening too.

### Deployment

`render.yaml` sets the app up on [Render](https://render.com)'s free plan, step by step in [docs/HOSTING.md](docs/HOSTING.md). The `Dockerfile` runs on any host with HTTPS, which browsers need for the microphone. Run one instance, because results are kept in memory.

## Project structure

```
app/        server: reading, checking, money, letter and PDF
static/     the web page, with one file of wording per language
samples/    the made-up calls and policy, with saved answers
evals/      sales calls with known answers, and the scoring
tests/      automatic tests
docs/       hosting, languages, pictures and the demo
```

## Privacy

- You can black out names and numbers on the policy pages. This happens on your device, and the words under a box are never sent.
- The server saves no files. A result stays in memory for an hour at most. There are no accounts and no database.
- Sarvam reads the files, and under its [privacy policy](https://www.sarvam.ai/privacy-policy) it may keep copies for a time and use them to improve its models. The app says so and asks for your agreement before the upload.
- The sample call, company and policy are made up.

## Use of AI

Besides the Sarvam models inside the app, AI tools were part of making it. Among other things, they were used to form ideas and to resolve issues and errors. [BUILDLOG.md](BUILDLOG.md) records the work day by day.

## Credits

[PDF.js](https://mozilla.github.io/pdf.js/) (Apache 2.0) draws the policy pages. The Anek and Tiro Telugu fonts are under the SIL Open Font License. The licences are in `static/pdfjs` and `static/fonts`.

Said vs Signed is an independent project. It is not connected to an insurance company or to IRDAI, and it does not give legal or financial advice.
