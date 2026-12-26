import { drawPage, shrinkPhoto } from "./page.js";

const TEXT = {
  en: {
    title: "Did the agent’s promise make it into your policy?",
    intro: "Add what the agent told you and the policy you got. We show where the two differ.",
    said: "What the agent said", signed: "What you signed",
    file: "I have a recording", speak: "I’ll say it", type: "I’ll type it",
    recording: "Call or meeting recording", record: "Start recording", stop: "Stop recording", recorded: "Recorded",
    speakHint: "Say what the agent promised, in Telugu.", typed: "What did the agent promise? One promise per line.",
    pdf: "Policy PDF, or photos of the pages", photos: "Take one clear photo of each page and choose them in order.", chosen: n => `${n} photos`, received: "Date you received the policy (optional)", receivedHint: "We use this to count the days left to cancel.",
    check: "Check my policy", sample: "Hear a sample call", sampleHint: "No policy with you? Listen to a made-up sales call and see what the policy really says.",
    noKey: "Checking your own files is not switched on yet. You can try the sample.",
    reading: "Reading your files. This can take a few minutes.", comparing: "Comparing every promise with the policy.",
    review: "Did we hear this right?", reviewIntro: "Fix any wrong words before we compare them with the policy.",
    compare: "Compare with the policy", back: "Start again", agent: "Agent", buyer: "You", speaker: "Speaker",
    problems: n => n === 1 ? "1 promise does not match" : `${n} promises do not match`,
    noProblems: "We found no mismatch", noPromises: "We found no clear promises",
    left: n => n === 1 ? "day left to cancel" : "days left to cancel", until: d => `Last day: ${d}. Check this date with the insurer.`,
    late: "The cancel period is over", lateHint: "You can still complain to the insurer in writing.",
    window: n => `days to cancel after you receive the policy`, noWindow: "Check the cancel period", noWindowHint: "We could not find it in this policy. Ask the insurer today.",
    listen: "Listen in Telugu", share: "Share with family", inTelugu: "In Telugu", findings: "Said and signed, side by side", page: n => `Page ${n}`, seePage: "Show on the page", close: "Close", noPage: "We could not open this page.",
    proposal: "Check your details in the proposal form", proposalHint: "Some buyers found details they never gave. Look for these in your papers, and write to the insurer if any are wrong.",
    proposalItems: ["Is the mobile number yours?", "Is the email yours?", "Are your income and job correct?", "Are your age and health answers correct?", "Is the signature yours?", "Is the nominee the person you chose?"],
    recalled: "What you remember", notFound: "We could not find this in the policy.", noClause: "We could not find a clear clause for this.",
    money: "What your money earns", guaranteed: "guaranteed, per year", projected: "a year if bonuses are paid, which is not guaranteed",
    moneyLine: (paid, amount, term) => `You pay ${paid} in total. After ${term} years you get ${amount} guaranteed.`,
    moneyLineP: (paid, amount, term) => `You pay ${paid} in total. After ${term} years the policy shows ${amount}, which is not guaranteed.`,
    moneyHint: "This is before tax. It does not count the value of the life cover.",
    letter: "Your cancellation letter", letterHint: "Fill in the parts in [brackets] and read it before you send it. We do not send it for you.",
    copy: "Copy letter", copied: "Copied", download: "Download letter",
    prepared: "This sale and policy are made up, and two AI voices read the call. The words heard and the matches are what Sarvam's models really answered, saved earlier.",
    pages: (a, b) => `We could read only ${a} of ${b} pages, so we cannot say that a promise is missing.`,
    foot: "Said vs Signed can make mistakes. It is not legal or financial advice.", offline: "We could not reach the server. Please try again.",
    mic: "We could not use your microphone. Allow it in the browser, or type instead.", needPdf: "Add your policy PDF or photos.", badPhoto: "We could not open this photo. Take it again, or choose another one.", needSaid: "Add what the agent said.",
  },
  te: {
    title: "ఏజెంట్ చెప్పిన మాట మీ పాలసీలో ఉందా?",
    intro: "ఏజెంట్ చెప్పింది, మీకు వచ్చిన పాలసీ ఇవ్వండి. రెండింటికీ తేడా ఎక్కడుందో చూపిస్తాం.",
    said: "ఏజెంట్ చెప్పింది", signed: "మీరు సంతకం చేసింది",
    file: "రికార్డింగ్ ఉంది", speak: "నేను చెబుతాను", type: "టైప్ చేస్తాను",
    recording: "కాల్ లేదా మీటింగ్ రికార్డింగ్", record: "రికార్డ్ చేయండి", stop: "ఆపండి", recorded: "రికార్డ్ అయింది",
    speakHint: "ఏజెంట్ ఏం హామీ ఇచ్చారో తెలుగులో చెప్పండి.", typed: "ఏజెంట్ ఏం హామీ ఇచ్చారు? ఒక్కో లైన్‌లో ఒక్కటి రాయండి.",
    pdf: "పాలసీ PDF, లేదా పేజీల ఫోటోలు", photos: "ప్రతి పేజీకి ఒక స్పష్టమైన ఫోటో తీసి, వరుసగా ఎంచుకోండి.", chosen: n => `${n} ఫోటోలు`, received: "పాలసీ మీకు అందిన తేదీ (తప్పనిసరి కాదు)", receivedHint: "రద్దు చేసుకోవడానికి ఎన్ని రోజులున్నాయో దీనితో లెక్కిస్తాం.",
    check: "నా పాలసీని పరిశీలించండి", sample: "నమూనా కాల్ వినండి", sampleHint: "మీ దగ్గర పాలసీ లేదా? ఒక కల్పిత కాల్ విని, పాలసీలో నిజంగా ఏముందో చూడండి.",
    noKey: "మీ సొంత ఫైళ్ల పరిశీలన ఇంకా మొదలవలేదు. నమూనా చూడవచ్చు.",
    reading: "మీ ఫైళ్లు చదువుతున్నాం. కొన్ని నిమిషాలు పట్టవచ్చు.", comparing: "ప్రతి హామీని పాలసీతో పోలుస్తున్నాం.",
    review: "మేము సరిగ్గా విన్నామా?", reviewIntro: "పాలసీతో పోల్చే ముందు తప్పు పదాలు ఉంటే సరిచేయండి.",
    compare: "పాలసీతో పోల్చండి", back: "మళ్ళీ మొదలుపెట్టండి", agent: "ఏజెంట్", buyer: "మీరు", speaker: "వ్యక్తి",
    problems: n => n === 1 ? "ఒక హామీ సరిపోలడం లేదు" : `${n} హామీలు సరిపోలడం లేదు`,
    noProblems: "తేడా ఏదీ కనిపించలేదు", noPromises: "స్పష్టమైన హామీలు కనిపించలేదు",
    left: n => "రోజుల్లోపు రద్దు చేసుకోవచ్చు", until: d => `చివరి తేదీ: ${d}. ఈ తేదీని కంపెనీతో నిర్ధారించుకోండి.`,
    late: "రద్దు గడువు ముగిసింది", lateHint: "మీరు ఇప్పటికీ కంపెనీకి రాతపూర్వకంగా ఫిర్యాదు చేయవచ్చు.",
    window: n => "రోజుల్లోపు రద్దు చేసుకోవచ్చు, పాలసీ అందిన తేదీ నుంచి", noWindow: "రద్దు గడువు తెలుసుకోండి", noWindowHint: "ఇది ఈ పాలసీలో మాకు కనిపించలేదు. ఈ రోజే కంపెనీని అడగండి.",
    listen: "తెలుగులో వినండి", share: "కుటుంబంతో పంచుకోండి", inTelugu: "తెలుగులో", findings: "చెప్పింది, సంతకం చేసింది పక్కపక్కన", page: n => `పేజీ ${n}`, seePage: "పేజీలో చూపించండి", close: "మూసివేయండి", noPage: "ఈ పేజీ తెరవలేకపోయాం.",
    proposal: "ప్రపోజల్ ఫారంలో మీ వివరాలు చూసుకోండి", proposalHint: "కొందరికి తాము ఇవ్వని వివరాలు కనిపించాయి. మీ పత్రాల్లో వీటిని చూడండి. ఏదైనా తప్పుగా ఉంటే కంపెనీకి రాయండి.",
    proposalItems: ["మొబైల్ నంబర్ మీదేనా?", "ఈమెయిల్ మీదేనా?", "మీ ఆదాయం, ఉద్యోగం సరిగ్గా ఉన్నాయా?", "మీ వయసు, ఆరోగ్య వివరాలు సరిగ్గా ఉన్నాయా?", "సంతకం మీదేనా?", "నామినీ మీరు ఎంచుకున్న వ్యక్తేనా?"],
    recalled: "మీకు గుర్తున్నది", notFound: "ఈ మాట పాలసీలో మాకు కనిపించలేదు.", noClause: "దీని గురించి స్పష్టమైన నిబంధన కనిపించలేదు.",
    money: "మీ డబ్బుకు వచ్చే రాబడి", guaranteed: "సంవత్సరానికి, గ్యారంటీగా", projected: "సంవత్సరానికి, బోనస్‌లు వస్తే. ఇది గ్యారంటీ కాదు",
    moneyLine: (paid, amount, term) => `మీరు మొత్తం ${paid} కడతారు. ${term} సంవత్సరాల తర్వాత గ్యారంటీగా ${amount} వస్తుంది.`,
    moneyLineP: (paid, amount, term) => `మీరు మొత్తం ${paid} కడతారు. ${term} సంవత్సరాల తర్వాత ${amount} రావచ్చని పాలసీలో ఉంది. ఇది గ్యారంటీ కాదు.`,
    moneyHint: "ఇది పన్నుకు ముందు లెక్క. లైఫ్ కవర్ విలువ ఇందులో కలపలేదు.",
    letter: "పాలసీ రద్దు లేఖ", letterHint: "[బ్రాకెట్లలో] ఉన్నవి నింపి, పంపే ముందు చదవండి. మేము దీన్ని పంపము.",
    copy: "లేఖ కాపీ చేయండి", copied: "కాపీ అయింది", download: "లేఖ డౌన్‌లోడ్ చేయండి",
    prepared: "ఈ కాల్, పాలసీ కల్పితం. కాల్‌ను రెండు AI గొంతులు చదివాయి. విన్న మాటలు, పోలికలు Sarvam మోడల్స్ ఇచ్చిన నిజమైన జవాబులు, ముందుగా సేవ్ చేసినవి.",
    pages: (a, b) => `${b} పేజీల్లో ${a} మాత్రమే చదవగలిగాం. అందుకే ఏదైనా హామీ పాలసీలో లేదని చెప్పలేం.`,
    foot: "Said vs Signed పొరపాట్లు చేయవచ్చు. ఇది న్యాయ లేదా ఆర్థిక సలహా కాదు.", offline: "సర్వర్ అందుబాటులో లేదు. మళ్ళీ ప్రయత్నించండి.",
    mic: "మీ మైక్ వాడలేకపోయాం. బ్రౌజర్‌లో అనుమతించండి లేదా టైప్ చేయండి.", needPdf: "మీ పాలసీ PDF లేదా ఫోటోలు ఇవ్వండి.", badPhoto: "ఈ ఫోటో తెరవలేకపోయాం. మళ్ళీ తీయండి, లేదా వేరేది ఎంచుకోండి.", needSaid: "ఏజెంట్ చెప్పింది ఇవ్వండి.",
  },
};

// Server messages in Telugu. tests/test_app.py checks that none is missing.
const ERRORS_TE = {
  "This policy is too long to check in one go.": "ఈ పాలసీ చాలా పెద్దది. ఒకేసారి పరిశీలించలేం.",
  "Sarvam could not read this policy.": "ఈ పాలసీని Sarvam చదవలేకపోయింది.",
  "Something went wrong on our side. Please try again.": "మా వైపు ఏదో పొరపాటు జరిగింది. మళ్ళీ ప్రయత్నించండి.",
  "We have reached today's limit. Please come back tomorrow, or try the sample.": "ఈ రోజు పరిమితి అయిపోయింది. రేపు రండి, లేదా నమూనా చూడండి.",
  "Add a Sarvam API key to check your own files. You can try the sample without one.": "మీ సొంత ఫైళ్ల పరిశీలన ఇంకా మొదలవలేదు. నమూనా చూడవచ్చు.",
  "The recording must be 20 minutes or shorter. Cut out the part with the promises.": "రికార్డింగ్ 20 నిమిషాల లోపు ఉండాలి. హామీలు చెప్పిన భాగం మాత్రమే ఇవ్వండి.",
  "Sarvam did not accept this app's key. The owner of the app needs to check it.": "ఈ యాప్ కీని Sarvam అంగీకరించలేదు. యాప్ యజమాని దాన్ని సరిచూడాలి.",
  "This app has no Sarvam credit left. You can still try the sample.": "ఈ యాప్‌లో Sarvam క్రెడిట్ అయిపోయింది. నమూనా మాత్రం చూడవచ్చు.",
  "Too many people are using this app right now. Please try again in a few minutes.": "ఇప్పుడు చాలామంది ఈ యాప్ వాడుతున్నారు. కొన్ని నిమిషాల తర్వాత మళ్ళీ ప్రయత్నించండి.",
  "This file is larger than 50 MB.": "ఈ ఫైల్ 50 MB కంటే పెద్దది.",
  "We could not open this PDF. If it has a password, remove it first.": "ఈ PDF తెరవలేకపోయాం. పాస్‌వర్డ్ ఉంటే ముందు దాన్ని తీసేయండి.",
  "We could not open these files. Add one PDF, or photos of the pages.": "ఈ ఫైళ్లు తెరవలేకపోయాం. ఒక PDF, లేదా పేజీల ఫోటోలు ఇవ్వండి.",
  "The policy must have between 1 and 100 pages.": "పాలసీలో 1 నుంచి 100 పేజీలు మాత్రమే ఉండాలి.",
  "We cannot read this kind of audio file.": "ఈ రకం ఆడియో ఫైల్ మేము చదవలేం.",
  "Add a recording, or tell us what the agent promised.": "రికార్డింగ్ ఇవ్వండి, లేదా ఏజెంట్ ఏం హామీ ఇచ్చారో చెప్పండి.",
  "The date you received the policy cannot be in the future.": "పాలసీ అందిన తేదీ రాబోయే తేదీ కాకూడదు.",
  "This check has expired. Please start again.": "ఈ పరిశీలన గడువు ముగిసింది. మళ్ళీ మొదలుపెట్టండి.",
  "Sarvam could not transcribe this audio.": "ఈ ఆడియోలోని మాటలను Sarvam రాయలేకపోయింది.",
  "We could not hear any words in this audio.": "ఈ ఆడియోలో మాటలేవీ వినిపించలేదు.",
  "Reading the policy took too long.": "పాలసీ చదవడానికి చాలా సమయం పట్టింది. మళ్ళీ ప్రయత్నించండి.",
  "The answer was cut short. Try a shorter recording.": "సమాధానం మధ్యలో ఆగిపోయింది. చిన్న రికార్డింగ్‌తో ప్రయత్నించండి.",
  "Sarvam's answer could not be read.": "Sarvam ఇచ్చిన సమాధానం చదవలేకపోయాం. మళ్ళీ ప్రయత్నించండి.",
};
const local = message => (lang === "te" && ERRORS_TE[message]) || message;

const $ = s => document.querySelector(s);
const view = $("#view"), player = $("#player"), statusBox = $("#status");
let lang = "te";
try { if (localStorage.getItem("lang") === "en") lang = "en"; } catch { /* storage is blocked */ }
let live = false, screen = start, mode = "file", sound = null, soundUrl = null, stopAt = null, run = 0;
const t = () => TEXT[lang];

function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter(c => c !== null && c !== undefined && c !== false));
  return node;
}
function show(next, focus = true) {
  screen = next;
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-lang]").forEach(b => b.setAttribute("aria-pressed", b.dataset.lang === lang));
  $("#foot").textContent = t().foot;
  view.replaceChildren(...next().filter(Boolean));
  if (focus) { view.focus({ preventScroll: true }); scrollTo(0, 0); }
}
const say = text => { statusBox.textContent = text; };
const clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const rupees = n => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(n);
const day = iso => new Date(`${iso}T00:00:00`).toLocaleDateString(lang === "te" ? "te-IN" : "en-IN", { day: "numeric", month: "long", year: "numeric" });

function setSound(file) {
  if (soundUrl) URL.revokeObjectURL(soundUrl);
  sound = file; soundUrl = file ? URL.createObjectURL(file) : null;
  player.pause(); player.removeAttribute("src");
  if (soundUrl) player.src = soundUrl;
}
function playButton(line) {
  if (!soundUrl || line.start === null || line.start === undefined) return null;
  return h("button", { type: "button", className: "play", onclick() {
    if (player.src !== soundUrl) player.src = soundUrl;
    player.currentTime = line.start; stopAt = line.end; player.play();
  } }, clock(line.start));
}
player.addEventListener("timeupdate", () => { if (stopAt !== null && player.currentTime >= stopAt) { player.pause(); stopAt = null; } });

async function call(url, options) {
  let response;
  try { response = await fetch(url, options); } catch { throw new Error(t().offline); }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof body.detail === "string" ? local(body.detail) : t().offline);
  return body;
}
async function finish(job, mine) {
  for (let wait = 300; ; wait = Math.min(wait * 1.5, 4000)) {
    const state = await call(`api/jobs/${job}`);
    if (mine !== run) return null;
    if (state.status === "done") return state.result;
    if (state.status === "failed") throw new Error(local(state.error));
    await new Promise(r => setTimeout(r, wait));
  }
}
async function busy(button, message, work) {
  const mine = ++run;
  button.disabled = true; say(message);
  try { await work(mine); if (mine === run) say(""); }
  catch (error) { if (mine === run) { say(""); fail(error.message); } }
  finally { button.disabled = false; }
}
function fail(message) {
  view.querySelector(".error")?.remove();
  // The recorder has its own buttons, which may be hidden, so take the last visible row.
  const row = [...view.querySelectorAll(".actions")].filter(x => x.offsetParent).at(-1);
  const error = h("p", { className: "error", role: "alert" }, message);
  row.before(error); error.scrollIntoView({ block: "center" });
}

const draft = { typed: "", policy: [], received: "" };
function start() {
  const file = h("label", { hidden: mode !== "file" }, h("span", {}, t().recording),
    h("input", { type: "file", accept: "audio/*,.m4a,.amr,.opus,.mp4", onchange: e => setSound(e.target.files[0] || null) }),
    mode === "file" && sound && h("span", { className: "soft" }, sound.name));
  const speak = h("div", { hidden: mode !== "speak" }, h("p", {}, t().speakHint), recorder());
  const type = h("label", { hidden: mode !== "type" }, h("span", {}, t().typed),
    h("textarea", { rows: 5, value: draft.typed, maxLength: 20000, oninput: e => { draft.typed = e.target.value; } }));
  const modes = h("div", { className: "modes" }, ["file", "speak", "type"].map(m =>
    h("button", { type: "button", "aria-pressed": String(m === mode), onclick() { if (m !== mode) { stopRecorder(); setSound(null); mode = m; show(start, false); } } }, t()[m])));
  const form = h("form", { onsubmit: submit, noValidate: true },
    h("div", { className: "pair" },
      h("fieldset", { className: "said" }, h("legend", {}, t().said), modes, file, speak, type),
      h("fieldset", { className: "paper" }, h("legend", { className: "signed" }, t().signed),
        h("label", {}, h("span", {}, t().pdf), h("input", { type: "file", accept: "application/pdf,.pdf,image/*", multiple: true, onchange: e => { draft.policy = [...e.target.files]; } }),
          h("small", { className: "soft" }, draft.policy.length > 1 ? t().chosen(draft.policy.length) : draft.policy[0]?.name || t().photos)),
        h("label", {}, h("span", {}, t().received), h("input", { type: "date", value: draft.received, onchange: e => { draft.received = e.target.value; } }),
          h("small", { className: "soft" }, t().receivedHint)))),
    !live && h("p", { className: "soft", style: "margin-top:1.5rem" }, t().noKey),
    h("div", { className: "actions" },
      h("button", { type: "submit", className: live ? "main" : "", disabled: !live }, t().check),
      h("button", { type: "button", className: live ? "" : "main", onclick: trySample }, t().sample)),
    h("p", { className: "soft" }, t().sampleHint));
  return [h("h1", {}, t().title), h("p", {}, t().intro), form];
}

let media = null;
function stopRecorder() { if (media?.state === "recording") { media.onstop = null; media.stop(); media.stream.getTracks().forEach(x => x.stop()); } media = null; }
function recorder() {
  const on = media?.state === "recording";
  return h("div", { className: "actions" },
    h("button", { type: "button", async onclick() {
      if (media?.state === "recording") return media.stop();
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const parts = [];
        media = new MediaRecorder(stream);
        media.ondataavailable = e => parts.push(e.data);
        media.onstop = () => {
          stream.getTracks().forEach(x => x.stop());
          const kind = media.mimeType.includes("mp4") ? "mp4" : media.mimeType.includes("ogg") ? "ogg" : "webm";
          setSound(new File(parts, `retelling.${kind}`, { type: media.mimeType })); media = null; show(start, false);
        };
        setSound(null); media.start(); show(start, false);
      } catch { fail(t().mic); }
    } }, on ? t().stop : t().record),
    sound && !on && h("span", {}, t().recorded));
}

let read = null, received = null, sample = false, policyFile = null;
async function submit(event) {
  event.preventDefault();
  if (mode === "type" ? !draft.typed.trim() : !sound) return fail(t().needSaid);
  if (!draft.policy.length) return fail(t().needPdf);
  view.querySelector(".error")?.remove();
  const body = new FormData();
  let chosen = draft.policy;
  body.set("source", mode === "file" ? "recording" : "retelling");
  if (mode === "type") body.set("typed", draft.typed); else body.set("audio", sound);
  await busy(event.submitter || view.querySelector("[type=submit]"), t().reading, async mine => {
    try {
      const ready = [];
      for (const file of chosen) ready.push(await shrinkPhoto(file)); // one at a time, to spare the phone's memory
      chosen = ready;
    } catch { throw new Error(t().badPhoto); }
    chosen.forEach(file => body.append("policy", file, file.name));
    const { job } = await call("api/read", { method: "POST", body });
    const result = await finish(job, mine);
    if (result) { read = result; received = draft.received || null; sample = false; policyFile = chosen; show(review); }
  });
}
async function trySample(event) {
  await busy(event.target, "", async mine => {
    const [data, heard] = await Promise.all([call("api/sample"), fetch("api/sample/call.mp3").then(r => r.ok ? r.blob() : null).catch(() => null)]);
    if (mine === run) { setSound(heard); read = data; received = data.received; sample = true; show(review); }
  });
}

function who(line) {
  if (line.speaker === "agent" || line.speaker === "buyer") return t()[line.speaker];
  return line.speaker === "" || read.source === "retelling" ? "" : `${t().speaker} ${Number(line.speaker) + 1 || line.speaker}`;
}
function review() {
  return [h("h1", {}, t().review), h("p", {}, t().reviewIntro),
    sample && h("p", { className: "notice" }, t().prepared),
    h("ol", { className: "lines" }, read.lines.map(line => h("li", {},
      h("div", { className: "soft" }, who(line), " ", playButton(line) || (line.start !== null && line.start !== undefined ? clock(line.start) : "")),
      h("textarea", { rows: 1, lang: "te", value: line.text, maxLength: 5000, readOnly: sample && !live, "aria-label": `${who(line)} ${line.start ?? ""}`, oninput: e => { line.text = e.target.value; } }),
      sample && lang === "en" && h("p", { className: "soft" }, line.english)))),
    h("div", { className: "actions" }, h("button", { type: "button", className: "main", onclick: compare }, t().compare), again())];
}
const again = () => h("button", { type: "button", onclick() { run++; say(""); setSound(null); show(start); } }, t().back);

let result = null, resultJob = null, letterText = "";
async function compare(event) {
  view.querySelector(".error")?.remove();
  await busy(event.target, t().comparing, async mine => {
    const body = { ...read, lines: read.lines.filter(x => x.text.trim()), received, sample };
    const { job } = await call("api/check", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const done = await finish(job, mine);
    if (done) { result = done; resultJob = job; letterText = done.letter; show(results); }
  });
}

function deadline() {
  const d = result.deadline;
  if (!d) return h("div", { className: "deadline late" }, h("b", {}, t().noWindow), t().noWindowHint);
  if (d.days_left === undefined) return h("div", { className: "deadline" }, h("b", {}, d.window_days), t().window(d.window_days));
  if (d.days_left < 0) return h("div", { className: "deadline late" }, h("b", {}, t().late), t().lateHint);
  return h("div", { className: "deadline" }, h("b", {}, d.days_left), h("strong", {}, t().left(d.days_left)), h("div", { className: "soft" }, t().until(day(d.last_day))));
}
async function showPage(clause) {
  const canvas = h("canvas", { "aria-label": t().page(clause.page), role: "img" });
  const sheet = h("div", { className: "sheet" }, canvas);
  const box = h("dialog", { onclose: () => box.remove(), onclick: e => { if (e.target === box) box.close(); } },
    h("div", { className: "where" }, h("strong", {}, t().page(clause.page)), h("button", { type: "button", onclick: () => box.close() }, t().close)), sheet);
  document.body.append(box); box.showModal();
  try {
    await drawPage(canvas, clause.page, sheet.clientWidth, sample ? null : policyFile);
    if (clause.box) {
      const [x1, y1, x2, y2] = clause.box.map(n => n * 100);
      const mark = h("div", { className: "mark-box", style: `left:${x1}%;top:${y1}%;width:${x2 - x1}%;height:${y2 - y1}%` });
      sheet.append(mark); mark.scrollIntoView({ block: "center" });
    }
  } catch (error) { console.warn(error); sheet.replaceChildren(h("p", { className: "error" }, t().noPage)); }
}
function finding(f) {
  const p = f.promise;
  return h("article", { className: `finding ${f.verdict}` }, h("h3", {}, f.headline[lang]),
    h("div", { className: "pair" },
      h("div", { className: "said" },
        h("div", { className: "where" }, result.source === "recording" ? t().said : t().recalled, playButton(p) || (p.start !== null && h("span", {}, clock(p.start)))),
        h("blockquote", { lang: "te" }, p.quote), lang === "en" && h("p", { className: "english" }, p.english)),
      f.clause
        ? h("div", { className: "paper" }, h("div", { className: "where" }, t().signed, h("span", {}, t().page(f.clause.page))), h("blockquote", { className: "clause", lang: "en" }, f.clause.quote),
            lang === "te" && f.clause.telugu && h("p", { className: "telugu", lang: "te" }, h("small", {}, t().inTelugu), f.clause.telugu),
            h("button", { type: "button", className: "see", onclick: () => showPage(f.clause) }, t().seePage))
        : h("div", { className: "empty" }, h("div", { className: "where" }, t().signed), f.verdict === "missing" ? t().notFound : t().noClause)));
}
async function share() {
  const text = `Said vs Signed\n\n${result.summary[lang]}\n\n${location.origin}`;
  if (navigator.share) return navigator.share({ text }).catch(() => {});
  open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener");
}
function returnsBlock() {
  const r = result.returns;
  if (!r) return null;
  const best = r.guaranteed || r.projected;
  return h("section", {}, h("h2", {}, t().money),
    h("p", {}, (r.guaranteed ? t().moneyLine : t().moneyLineP)(rupees(r.total_paid), rupees(best.amount), r.term_years)),
    h("div", { className: "rates" }, ["guaranteed", "projected"].filter(k => r[k]).map(k => h("div", {}, h("b", {}, `${r[k].yearly_return}%`), t()[k]))),
    h("p", { className: "soft", style: "margin-top:1rem" }, t().moneyHint));
}
function results() {
  const bad = result.findings.filter(f => f.verdict === "differs" || f.verdict === "missing").length;
  const title = bad ? t().problems(bad) : result.findings.length ? t().noProblems : t().noPromises;
  const area = h("textarea", { className: "letter", lang: "en", value: letterText, "aria-label": t().letter, oninput: e => { letterText = e.target.value; } });
  return [
    h("section", { className: "top" }, h("h1", {}, title), deadline()),
    result.prepared && h("p", { className: "notice", style: "margin-top:1.5rem" }, t().prepared),
    result.pages_read < result.pages_total && h("p", { className: "notice", style: "margin-top:1.5rem" }, t().pages(result.pages_read, result.pages_total)),
    (live || result.prepared) && h("div", { className: "actions" }, h("button", { type: "button", onclick(e) {
      busy(e.currentTarget, "", async () => {
        const response = await fetch(`api/jobs/${resultJob}/voice`);
        if (!response.ok) throw new Error(t().offline);
        stopAt = null; player.src = URL.createObjectURL(await response.blob()); await player.play();
      });
    } }, t().listen),
      h("button", { type: "button", onclick: share }, t().share)),
    result.findings.length > 0 && h("section", {}, h("h2", {}, t().findings), result.findings.map(finding)),
    returnsBlock(),
    h("section", {}, h("h2", {}, t().proposal), h("p", {}, t().proposalHint),
      h("ul", { className: "ticks" }, t().proposalItems.map(item => h("li", {}, h("label", {}, h("input", { type: "checkbox" }), item))))),
    bad > 0 && h("section", {}, h("h2", {}, t().letter), h("p", {}, t().letterHint), area),
    h("div", { className: "actions" },
      bad > 0 && h("button", { type: "button", className: "main", async onclick(e) {
        const button = e.currentTarget;
        try { await navigator.clipboard.writeText(letterText); button.textContent = t().copied; } catch { area.select(); }
      } }, t().copy),
      bad > 0 && h("button", { type: "button", onclick() {
        const url = URL.createObjectURL(new Blob([letterText], { type: "text/plain" }));
        h("a", { href: url, download: "cancellation-letter.txt" }).click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
      } }, t().download), again()),
  ];
}

document.querySelectorAll("[data-lang]").forEach(b => b.addEventListener("click", () => { lang = b.dataset.lang; try { localStorage.setItem("lang", lang); } catch { /* storage is blocked */ } say(""); show(screen, false); }));
live = (await call("api/status").catch(() => ({ live: false }))).live;
show(start, false);
