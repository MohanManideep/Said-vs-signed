# Said vs Signed

Check what an insurance agent told you, in Telugu, against the policy you signed.

- Add a recording of the sale, say what you were promised, or type it.
- Add the policy PDF.
- See each promise beside the clause that agrees with it or differs from it.
- See the real yearly return, the days left to cancel, and a draft cancellation letter.

Built for the Sarvam Year-End Hackathon, Save More Money track.

## Status

The app runs from start to finish on a made-up sample. **No Sarvam model has been run yet**, because we do not have an API key set up. The sample transcript and the model answers in `samples/` were written by hand. The app says so on screen. See [BUILDLOG.md](BUILDLOG.md) for what was made when.

## How it works

1. **Saaras v4** turns the call into text with speakers and times.
2. **Document AI Parse** reads the policy, page by page.
3. You correct any wrong words.
4. **Sarvam 105B** lists the promises, finds the clause for each, and reads the policy's figures.
5. Our own code decides what to show:
   - A promise or clause is used only if its exact words are in the source.
   - A figure is used only if the number is in its quote.
   - Payment years are compared as numbers, whatever the model said.
   - Other mismatches need a second, sceptical look by the model.
   - "Not in the policy" needs two searches and every page read.
   - Anything else is shown as "not sure".
6. **Bulbul v4 Flash** reads the summary aloud in Telugu.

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

## Privacy

- Files are sent to Sarvam for reading. Our server keeps no copy of them after that.
- Results stay in memory for up to an hour or until the server restarts.
- `SVS_CACHE_DIR` stores Sarvam's replies on disk to save credit. Use it only for development.
- The sample policy, company and conversation are invented.

## Limits

- Life insurance savings policies only, up to 100 pages.
- No return is shown for money-back or income policies.
- There is no login or rate limit. Add one before putting a server with a real key on the public internet.
- It can make mistakes. It is not legal or financial advice.

## Fonts

Anek Telugu and Tiro Telugu, under the SIL Open Font License. The licences are in `static/fonts`.
