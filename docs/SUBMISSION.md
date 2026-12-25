# Submission text (draft)

Check every claim against the finished app before you submit.

**Name:** Said vs Signed

**Track:** Save More Money

**One line:** Check what an insurance agent told you, in Telugu, against the policy you signed.

**Problem**
Agents sell in Telugu. The policy arrives in English. Life insurers received 26,667 mis-selling complaints in 2024-25, up 14.3% ([Business Standard, from IRDAI's annual report](https://www.business-standard.com/finance/insurance/misselling-grievances-against-life-insurers-up-14-in-fy25-says-irdai-126010101087_1.html)). We sorted 147 public decisions, mostly from 2012 to 2017. In about 71 the promise was not in the policy at all. In about 31 the buyer was told to pay once or fewer times than the policy asked.

**What it does**
- Hears the sales call, or your own retelling, in Telugu mixed with English.
- Puts each promise beside the clause, highlighted on the policy page.
- Works out the real yearly return.
- Shows how many days are left to cancel, and drafts the letter.
- Explains the result aloud in Telugu.

**How we use Sarvam**
- Saaras v4: the call, with speakers and times
- Document AI Parse: the policy, with the place of each clause on the page
- Sarvam 105B: finding promises and matching clauses
- Bulbul v4 Flash: the spoken summary

**What makes it careful**
The model suggests, and our code decides. It never writes a quote: it points to numbered lines and passages, and we show the original words. A figure must be in its passage. A promise is called missing only after three searches of every page. Anything doubtful is shown as "not sure".

**Results on our test cases:** [run `python -m evals.run` and paste the totals]

**Links:** [app] [code] [video]

## Before you submit

- [ ] Every progress post is up, with both tags
- [ ] The repository is public and has a commit for each day
- [ ] The README status is up to date
- [ ] Security checks are done: `npx wren-security check .` and `bandit -r app`
- [ ] No key in the repository
- [ ] The daily limit is set on the public site
- [ ] A Telugu speaker has read every Telugu sentence in the app
