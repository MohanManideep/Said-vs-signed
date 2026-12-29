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

## 26 December 2026, online, and easier for a family

Written with Claude Code.

- The app is online at https://said-vs-signed-ws6o.onrender.com. Its first real checks failed until the Sarvam key was entered again. On the way we found that error messages could land in a hidden part of the page. Now they always show.
- Each policy clause is also shown in Telugu, under the original words.
- Photos of a paper policy work as well as a PDF. The phone makes them smaller and upright before sending.
- A button shares the result with family.
- Three new sales talks and a third policy, in the style of a real income plan. First try: 23 of 30 right over two runs, 3 not sure, 3 overlooked, 1 wrong. Two causes, both fixed: the app dropped "hospital costs are covered" and "it is a government scheme" as if they were chatter, and it could call a promise missing after it had already found the subject in the policy.
- Our test call with added noise at phone quality was still understood, figures included. Both voices in it are Bulbul's, so a call between real people is still to be tested.
- The sample is now a call you can hear. Before, we wrote its text ourselves. Now Saaras v4 transcribed a call read by two Bulbul voices, and every promise plays from that recording. English readers get a translation of each line, which we wrote.
- The README now starts with the live app, a short demo and the reason for building this.

Later the same day, more languages and a faster start:

- "Be the agent": tap, type or say one promise, and the sample policy answers. The policy's figures are read in advance, so an answer takes about 3 seconds.
- Hindi, Tamil and Kannada, for the call, the screens, the translations and the voice. Each has its own made-up call, which the app plays. Each sample is a clean run that we chose from up to four.
- Checking translations by hand showed serious mistakes: "on death" became "if murdered", and 10 lakh became 20 lakh. Now code checks the script and figures, a slower second reader compares the facts, and Sarvam Translate steps in when a clause fails.
- In the Hindi call the model swapped the seller and the buyer in half of the lines. Now it names the seller once, from the whole call, and our code keeps to that.
- Where our code knows the figure, the policy's side is shown in a few large words. Things that match, the proposal checklist and the letter are folded away.
- A review on a real blank LIC policy showed a heading as if it were a rule. Now the app moves on to the text below the heading. It also says when a policy names fewer than the 30 days to cancel that apply [since 2024](https://www.amsshardul.com/insight/simplified-norms-to-protect-policyholders/).
- Six more languages: Malayalam, Marathi, Bengali, Gujarati, Punjabi and Odia. That makes ten. Each has its own call.
- The first Odia test accused an honest agent. The second reader thought that "there is no guarantee for the bonus" went against a policy that says the same. Its instructions now cover that.
- We had given Saaras v4 a list of insurance words to listen for. It then heard them in a greeting that never said them. The list is gone.
- One PDF to send to the company, with the clauses marked on copies of the policy pages.
- Drafts for posts, the video and the submission are no longer kept in this repository.

## 27 December 2026, less waiting

Written with Claude Code.

- The app now reads the call and the policy at the same time. Before, the policy waited for the call.
- While you wait, the page shows how many policy pages are read and how many promises are checked, in all eleven languages of the screens.
- A shared link now shows a picture: what the agent said beside what the policy says.
- GitHub ran our "keep the app awake" job only three times in 13 hours, and the sleeping server refused all three visits. We removed the job. On Render the app now visits itself every 10 minutes.
- Sarvam Prism is now the second reader. We compared it with the slow Sarvam 105B reader on 98 pairs of promise and clause. They agreed on 92, and Prism was unsure about the other 6. So Prism decides when it is sure, and 105B decides the rest. On 24 new pairs written to be tricky, both were right every time. Prism took about 0.4 seconds, 105B about 2.5.
- Full run with Prism, without saved replies: 125 of 129 right, 4 not sure, none wrong. The day before it was 119 and 10. Answers vary from run to run, so not all of that comes from Prism.
- A written review of the live app led to these changes. "Be the agent" is now "Did your agent say one of these?". "Check your own policy" is at the top. A note beside the upload says what happens to the files. File types and size limits are shown. Each result says how it was checked. The days left and the yearly return explain themselves. Matches and doubts are listed apart. A policy page shows that it is opening. There is a help section with the regulator's free number.
- Calls in English work too. We tested one made-up call read by two Bulbul voices and one honest agent: 8 of 8 right.
- Results are now deleted after an hour by a timer. Before, they stayed until the next visitor came.
- Security scans again: Wren found nothing in the browser code, and bandit found nothing in the Python code.

## 28 December 2026, honest about doubt

Written with Claude Code, after a second written review of the live app.

- The heading said "We found no mismatch" even when some promises were still "not sure". Now it says how many we are not sure about, and that list is always open.
- "Start again" clears your text, files and date. Before, they stayed on the screen.
- On the English screen the result is now read aloud in English. Before, it was in Telugu.
- We found a mistake of our own from the day before: the English screen offered "English" as the spoken language, but sent "Telugu" unless you chose it again. Fixed.
- New demo video with the current screens. It shows Sarvam Prism, and the start page as it is now.

## 29 December 2026, last checks

Written with Claude Code.

- We ran the whole live app once in English and once in Telugu, with a recording and a PDF. Both took about 40 seconds, and all five promises were judged right each time.
- That test showed that translations came very late. One hard clause failed our check again and again, and the finished translations waited for it: 104 seconds in one Telugu run, although three of the four were ready after 17. Now each translation appears as soon as it passes.
- The README had two privacy sections. Now there is one.
- Security scans once more. Wren found nothing in the browser code, and bandit found nothing in the Python code. pip-audit lists one open problem in Pillow (CVE-2026-137940), in a part that we do not use.

A third written review of the live app led to these changes:

- We could repeat its most serious finding. With a policy that says nothing about taking money out early, both AI readers now and then used the maturity clause as proof against "take it out any time". Now such a promise is called different only if a clause is about leaving early. Otherwise we say that we are not sure, or that the policy does not mention it. The case is now part of our tests.
- When some pages could not be read, that comes first, on the screen and in the spoken summary. We no longer say "We found no mismatch" then.
- The PDF now has every promise, also those that match or are not clear, and both yearly returns. It has fewer half-empty pages. The PDF and letter of the made-up sample say "DEMONSTRATION ONLY".
- The sample shows the same clauses in all ten languages: the one with the amount and the years, and the one with the 30% surrender value. Hindi and Bengali were recorded again for this.
- A note beside the microphone says that Sarvam AI receives what you say.
- "Start again" clears everything. After the sample you can also go back to what you had filled in. The spoken summary has pause and speed controls.
- Full run: 138 of 140 right, 2 not sure, none wrong. After it we loosened the new rule for promises of a regular income, and tried only that talk again.

New screens, and the rest of that review:

- The app has a new look. The page is a contract that someone went through with a red pen: a wavy line under what was said, and what the policy says instead. Red and green are used only for a mismatch and a match. A first version in bright yellow and purple was dropped the same day, because the yellow looked like a political party's.
- The result shows one promise at a time, the money as three bars, and then what to do now.
- Checking your own policy is now three steps. You see every page first, can move, remove or black it out, and agree before anything is sent. The black boxes are painted in on the device.
- The PDF starts with pages in the buyer's own language. The screen also shows the letter in that language, so that the buyer knows what the English one says.
- English has its own sample call. Before, it borrowed the Telugu one.
- The clips of two sentences no longer overlap. We measure the pauses in the sound and cut there.
- An address for help can be set without changing the code.
- Two mistakes of our own, found while testing. The new screens could not open the sample's policy page for a while. And in one real upload the model pointed to the page header as its evidence, so the promise was "not sure". A line that stands on three or more pages is no longer accepted as evidence, and a promise left open that way gets a third reading.
- Full run after all this: 134 of 140 right, 6 not sure, none wrong. The run before gave 138 and 2. We ran the five talks with the doubts again, and all but one came out right, so we put this down to the model's answers varying. We show the newer, lower score.
- New demo video and pictures.

A fourth written review, and the owner's look at the website on a computer:

- On a computer the page was only the phone page made wider. Now it has its own layout: what was said and what was signed stand beside each other.
- Beside a "not sure" we showed the nearest clause, even one about something else. Now a clause is shown only if a second reader tied it to the promise. Otherwise we say that we found no clear clause.
- The PDF takes about a third of the computing time. Several at once are made one after another. The button shows that it is working, and offers another try if it fails.
- "Start again" also clears the answer to a single promise. That answer now says that it was compared with a made-up policy.
- The result begins with four counts: do not match, not in the policy, not sure, match.
- The microphone stops as soon as the visitor leaves the place where they pressed the button.
- The demo video was recorded just before these changes.
- One more upload on the live site showed two leftovers. "Pay once" was right, but stood beside the amount instead of the 10 years, and a greeting was listed as a "not sure" promise. Both are fixed.

A fifth review (9 of 10) named three last points:

- The yearly return was sometimes left out although the policy had the figures. We could repeat it: the model often overlooked a plain "Premium: Rs. 25,000 per annum". Now it reads again with clearer instructions when a figure is missing. In a small test on the real model, six of six readings then worked. If a figure is still missing, the page says which one.
- The shared summary of the sample begins by saying that it is made up.
- The waiting screen says that the comparison usually takes one to two minutes.
- On a computer the page you black out was too small to read. It now fills the box.
- A full recheck of every screen in eleven languages found two small faults, both fixed: changing the language while waiting hid the waiting screen, and an emptied transcript gave the wrong message. A replay of the 140 test promises on the final code, mostly from saved answers, gave 133 right, 7 not sure and none wrong.
