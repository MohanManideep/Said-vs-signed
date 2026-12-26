# Said vs Signed

Check what an insurance agent told you, in Telugu, against the policy you signed.

- Add a recording of the sale, say what you were promised, or type it.
- Add the policy PDF, or photos of the paper pages.
- See each promise beside the clause that agrees with it or differs from it, and open that clause on the policy page.
- In Telugu, read each clause in both languages, and share the result with your family.
- See the real yearly return, the days left to cancel, and a draft cancellation letter.

Built for the Sarvam Year-End Hackathon, Save More Money track.

## Status

The app works from start to finish on real Sarvam models: a recorded Telugu call and a PDF go in, and the comparison comes out. So far it has been tried only on made-up policies and calls.

| Last full run, 26 December 2026 | Result |
|---|---|
| Promises judged right by Sarvam 105B (14 made-up sales talks, three policies) | 55 of 58 |
| Shown as "not sure" | 3 |
| Wrong, overlooked, or an honest agent accused | 0 |
| Sample policy read by Document AI | all 6 pages, tables included |
| Three of those pages as tilted, blurred photos (simulated) | every word right |

These cases were used to tune the prompts, so expect lower scores on new material. On their first try, before any change, the three newest talks scored 23 of 30 over two runs: 3 not sure, 3 overlooked, 1 wrong, and no honest agent accused. Answers also vary a little from run to run. The sample inside the app replays Sarvam 105B's saved answers, and says so on screen. See [BUILDLOG.md](BUILDLOG.md) for what was made when.

## How it works

1. **Saaras v4** turns the call into text with speakers and times.
2. **Document AI Parse** reads the policy, page by page.
3. You correct any wrong words.
4. **Sarvam 105B** lists the promises, finds the clause for each, and reads the policy's figures.
5. Our own code decides what to show:
   - The model never writes a quote. We number the lines and policy passages, it answers with numbers, and we show the original words.
   - A figure is used only if the number is in its passage and two readings agree.
   - Payment years are compared as numbers, whatever the model said.
   - Any other match or mismatch needs a second reader who does not see the first verdict.
   - "Not in the policy" needs three searches, and every page read.
   - "It may be more" is a hope, so it never counts against the agent.
   - Anything else is shown as "not sure".
6. **Sarvam 105B** translates the clauses we show into Telugu. If a figure is lost, we leave the translation out.
7. **Bulbul v4 Flash** reads the summary aloud in Telugu.

The buyer sees quotes, translations of quotes, and fixed sentences. Free text from a model is never shown.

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

The Sarvam key stays on the server. Three limits protect the credit, and all start again at midnight in India:

- `SVS_DAILY_RUPEES` (40): paid work stops when the day's estimated cost reaches this.
- `SVS_DAILY_LIMIT` (30): most files, checks and voice summaries a day.
- `SVS_VISITOR_LIMIT` (5): the same for one visitor.

The counts live in memory, so a restart also resets them. The unchanged sample uses saved answers and costs nothing.

## Privacy

- Files are sent to Sarvam for reading. Our server keeps no copy of them after that.
- Results stay in memory for up to an hour or until the server restarts.
- `SVS_CACHE_DIR` stores Sarvam's replies on disk to save credit. Use it only for development.
- The sample policy, company and conversation are invented.

## Limits

- Life insurance savings policies only, up to 100 pages. Recordings up to 20 minutes.
- No return is shown for money-back or income policies.
- There is no login. A few determined visitors could use up the daily limit.
- It can make mistakes. It is not legal or financial advice.

## Other people's work

PDF.js (Apache 2.0) draws the policy pages. Its licences are in `static/pdfjs`. Anek Telugu and Tiro Telugu are under the SIL Open Font License. The licences are in `static/fonts`.
