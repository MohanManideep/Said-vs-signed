import { drawPage, getReady, shrinkPhoto } from "./page.js";
import * as te from "./lang/te.js";
import * as en from "./lang/en.js";
import * as hi from "./lang/hi.js";
import * as ta from "./lang/ta.js";
import * as kn from "./lang/kn.js";
import * as ml from "./lang/ml.js";
import * as mr from "./lang/mr.js";
import * as bn from "./lang/bn.js";
import * as gu from "./lang/gu.js";
import * as pa from "./lang/pa.js";
import * as or from "./lang/or.js";

const LANGUAGES = { te, en, hi, ta, kn, ml, mr, bn, gu, pa, or };
const NAMES = { te: "తెలుగు", hi: "हिन्दी", ta: "தமிழ்", kn: "ಕನ್ನಡ",
  ml: "മലയാളം", mr: "मराठी", bn: "বাংলা", gu: "ગુજરાતી", pa: "ਪੰਜਾਬੀ", or: "ଓଡ଼ିଆ" };
const local = message => LANGUAGES[lang].errors?.[message] || message;

const $ = s => document.querySelector(s);
const view = $("#view"), player = $("#player"), statusBox = $("#status");
let lang = "te";
try { if (localStorage.getItem("lang") in LANGUAGES) lang = localStorage.getItem("lang"); } catch { /* storage is blocked */ }
let live = false, screen = start, mode = "file", sound = null, soundUrl = null, stopAt = null, run = 0;
const t = () => LANGUAGES[lang].text;
const voice = () => lang === "en" ? "te" : lang; // the sample call in English screens is the Telugu one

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
  $("#lang").value = lang; $("#english").hidden = lang === "en";
  $("#foot").replaceChildren(help(), h("p", {}, t().about, " ", t().foot));
  view.replaceChildren(...next().filter(Boolean));
  if (focus) { view.focus({ preventScroll: true }); scrollTo(0, 0); }
}
const motion = () => matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
const say = text => { statusBox.textContent = text; };
const clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const rupees = n => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(n);
const day = iso => new Date(`${iso}T00:00:00`).toLocaleDateString(`${lang}-IN`, { day: "numeric", month: "long", year: "numeric" });

function setSound(file) {
  if (soundUrl) URL.revokeObjectURL(soundUrl);
  sound = file; soundUrl = file ? URL.createObjectURL(file) : null;
  player.pause(); player.removeAttribute("src");
  if (soundUrl) player.src = soundUrl;
}
function playButton(line, url = soundUrl) {
  if (!url || line.start === null || line.start === undefined) return null;
  return h("button", { type: "button", className: "play", onclick() {
    if (player.src !== new URL(url, location).href) player.src = url;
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
function showProgress(progress) {
  // Each step is [done, total]. A step that has not begun is not listed.
  const steps = Object.keys(t().steps).filter(step => progress?.[step]?.[1]);
  if (!steps.length) return;
  let list = statusBox.querySelector("ul");
  if (!list) statusBox.append(list = h("ul", { className: "steps" }));
  list.replaceChildren(...steps.map(step => {
    const [done, total] = progress[step];
    return h("li", { className: done === total ? "done" : "" },
      h("span", {}, t().steps[step], total > 1 ? ` ${done}/${total}` : ""),
      total > 1 && h("progress", { max: total, value: done, "aria-hidden": "true" }));
  }));
}
async function finish(job, mine) {
  for (let wait = 300; ; wait = Math.min(wait * 1.5, 4000)) {
    const state = await call(`api/jobs/${job}`);
    if (mine !== run) return null;
    if (state.status === "done") return state.result;
    if (state.status === "failed") throw new Error(local(state.error));
    if (statusBox.textContent) showProgress(state.progress);
    await new Promise(r => setTimeout(r, wait));
  }
}
async function busy(button, message, work) {
  const mine = ++run;
  button.disabled = true; say(message);
  try { await work(mine); if (mine === run) say(""); }
  catch (error) { if (mine === run) { say(""); fail(error.message, button); } }
  finally { button.disabled = false; }
}
function fail(message, button) {
  view.querySelector(".error")?.remove();
  // Beside the button that was pressed. The recorder's own row may be hidden, so otherwise take the last visible one.
  const row = button?.closest(".own, .actions") || button?.closest(".chips") || [...view.querySelectorAll(".actions")].filter(x => x.offsetParent).at(-1);
  const error = h("p", { className: "error", role: "alert" }, message);
  row.before(error); error.scrollIntoView({ block: "center" });
}

// One promise against the sample policy.
let chips = {}, own = "", tried = null, answer = null;
async function ask(button, fields) {
  view.querySelector(".error")?.remove();
  answer?.replaceChildren();
  await busy(button, "", async mine => {
    const body = new FormData();
    body.set("spoken", lang);
    for (const [name, value] of Object.entries(fields)) body.set(name, value);
    if (!("promise" in fields)) answer.replaceChildren(h("p", { className: "waiting" }, t().trying));
    try {
      const { job } = await call("api/try", { method: "POST", body });
      const found = await finish(job, mine);
      if (!found) return;
      tried = found; resultJob = job;
      if (found.heard) own = found.heard;
      showAnswer(); translate();
    } catch (error) { answer.replaceChildren(); throw error; }
  });
}
function showAnswer() {
  result = tried; sample = true;
  const field = view.querySelector(".own input");
  if (field && own) field.value = own;
  answer.replaceChildren(...tried.findings.length ? tried.findings.map(finding) : [h("p", { className: "waiting" }, t().noPromises)]);
  answer.scrollIntoView({ block: "start", behavior: motion() });
}
function tryBox() {
  const list = h("div", { className: "chips" });
  const language = voice();
  answer = h("div", { className: "answer", "aria-live": "polite" });
  const fill = promises => list.replaceChildren(...promises.map(p =>
    h("button", { type: "button", onclick: e => { own = ""; ask(e.currentTarget, { promise: p.id }); } }, lang === "en" ? p.english : p.quote)));
  if (chips[language]) fill(chips[language]);
  else call(`api/sample/promises/${language}`).then(found => { chips[language] = found; fill(found); }).catch(() => {});
  const text = h("input", { type: "text", value: own, maxLength: 300, "aria-label": t().tryOwn, placeholder: t().tryOwn, oninput: e => { own = e.target.value; } });
  const mic = recordButton(file => ask(mic, { audio: file }), 28);
  const form = h("form", { className: "own", noValidate: true, onsubmit(e) {
    e.preventDefault();
    if (own.trim()) ask(e.submitter || form.querySelector("[type=submit]"), { typed: own }); else text.focus();
  } }, text, h("button", { type: "submit" }, t().tryGo), mic);
  if (tried) setTimeout(() => { if (answer.isConnected) { showAnswer(); translate(); } });
  return h("section", { className: "try" }, h("h2", {}, t().tryTitle), h("p", {}, t().tryHint), list, live && form, live && h("p", { className: "soft goes" }, t().goesTo), answer);
}
/** A button that records until it is pressed again, or for at most so many seconds. */
function recordButton(done, longest) {
  let recorder = null;
  const button = h("button", { type: "button", async onclick() {
    if (recorder) return recorder.stop();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const parts = [];
      recorder = new MediaRecorder(stream);
      const timer = setTimeout(() => recorder?.stop(), longest * 1000);
      recorder.ondataavailable = e => parts.push(e.data);
      recorder.onstop = () => {
        clearTimeout(timer); stream.getTracks().forEach(x => x.stop());
        const type = recorder.mimeType, kind = ["mp4", "ogg"].find(x => type.includes(x)) || "webm";
        recorder = null; button.textContent = t().record; button.classList.remove("on");
        if (button.isConnected) done(new File(parts, `promise.${kind}`, { type }));
      };
      recorder.start(); button.textContent = t().stop; button.classList.add("on");
    } catch { fail(t().mic); }
  } }, t().record);
  return button;
}

const draft = { typed: "", policy: [], received: "", spoken: null };
function start() {
  const file = h("label", { hidden: mode !== "file" }, h("span", {}, t().recording),
    h("input", { type: "file", accept: "audio/*,.m4a,.amr,.opus,.mp4", onchange: e => setSound(e.target.files[0] || null) }),
    h("small", { className: "soft" }, t().audioLimit), mode === "file" && sound && h("span", { className: "soft" }, sound.name));
  const speak = h("div", { hidden: mode !== "speak" }, h("p", {}, t().speakHint), h("p", { className: "soft" }, t().goesTo), recorder());
  const spoken = h("label", { hidden: mode === "type" }, h("span", {}, t().spoken),
    h("select", { onchange: e => { draft.spoken = e.target.value; } },
      Object.entries({ ...NAMES, en: "English" }).map(([code, name]) => h("option", { value: code, lang: code, selected: code === (draft.spoken || lang) }, name))));
  const type = h("label", { hidden: mode !== "type" }, h("span", {}, t().typed),
    h("textarea", { rows: 5, value: draft.typed, maxLength: 20000, oninput: e => { draft.typed = e.target.value; } }));
  const modes = h("div", { className: "modes" }, ["file", "speak", "type"].map(m =>
    h("button", { type: "button", "aria-pressed": String(m === mode), onclick() { if (m !== mode) { stopRecorder(); setSound(null); mode = m; show(start, false); } } }, t()[m])));
  const form = h("form", { onsubmit: submit, noValidate: true },
    h("div", { className: "pair" },
      h("fieldset", { className: "said" }, h("legend", {}, t().said), modes, spoken, file, speak, type),
      h("fieldset", { className: "paper" }, h("legend", { className: "signed" }, t().signed),
        h("label", {}, h("span", {}, t().pdf), h("input", { type: "file", accept: "application/pdf,.pdf,image/*", multiple: true, onchange: e => { draft.policy = [...e.target.files]; } }),
          h("small", { className: "soft" }, draft.policy.length > 1 ? t().chosen(draft.policy.length) : draft.policy[0]?.name || t().photos, " ", t().pdfLimit)),
        h("label", {}, h("span", {}, t().received), h("input", { type: "date", value: draft.received, onchange: e => { draft.received = e.target.value; } }),
          h("small", { className: "soft" }, t().receivedHint)))),
    h("section", { className: "privacy" }, h("h3", {}, t().privacy), h("ul", {}, t().privacyItems.map(item => h("li", {}, item))),
      link("https://www.sarvam.ai/privacy-policy", t().privacyLink)),
    !live && h("p", { className: "soft", style: "margin-top:1.5rem" }, t().noKey),
    h("div", { className: "actions" }, h("button", { type: "submit", className: live ? "main" : "", disabled: !live }, t().check)));
  const heading = h("h2", { tabIndex: -1 }, t().own);
  return [h("h1", {}, t().title), h("p", {}, t().intro),
    h("div", { className: "actions" },
      live && h("button", { type: "button", className: "main", onclick() { heading.scrollIntoView({ behavior: motion() }); heading.focus({ preventScroll: true }); } }, t().own),
      h("button", { type: "button", className: live ? "" : "main", onclick: trySample }, t().sample)),
    h("p", { className: "soft" }, t().sampleHint),
    tryBox(), heading, form];
}

const link = (href, text) => h("a", { href, target: "_blank", rel: "noopener" }, text);
const help = () => h("details", {}, h("summary", {}, t().help),
  h("p", {}, t().helpPolicy, " ", link("https://bimabharosa.irdai.gov.in/", "Bima Bharosa")),
  h("p", {}, t().helpApp, " ", link("https://github.com/MohanManideep/Said-vs-signed/issues", t().helpLink)));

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
  body.set("spoken", draft.spoken || lang);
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
    const [data, heard] = await Promise.all([call(`api/sample?language=${voice()}`), fetch(`api/sample/call/${voice()}`).then(r => r.ok ? r.blob() : null).catch(() => null)]);
    if (mine !== run) return;
    stopRecorder(); ownSound = sound;
    setSound(heard); read = data; received = data.received; sample = true;
    await check(mine);
  });
}

function who(line) {
  if (line.speaker === "agent" || line.speaker === "buyer") return t()[line.speaker];
  return line.speaker === "" || read.source === "retelling" ? "" : `${t().speaker} ${Number(line.speaker) + 1 || line.speaker}`;
}
function review() {
  return [h("h1", {}, t().review), h("p", {}, t().reviewIntro),
    h("ol", { className: "lines" }, read.lines.map(line => h("li", {},
      h("div", { className: "soft" }, who(line), " ", playButton(line) || (line.start !== null && line.start !== undefined ? clock(line.start) : "")),
      h("textarea", { rows: 1, value: line.text, maxLength: 5000, "aria-label": `${who(line)} ${line.start ?? ""}`, oninput: e => { line.text = e.target.value; } })))),
    h("div", { className: "actions" }, h("button", { type: "button", className: "main", onclick: compare }, t().compare), again())];
}
// "Start again" clears everything. After the sample, the visitor can also go back to what they had filled in.
let ownSound = null;
const again = () => {
  const leave = () => { run++; say(""); read = received = policyFile = null; show(start); };
  const filled = sample && (ownSound || draft.typed.trim() || draft.policy.length || draft.received);
  return [filled && h("button", { type: "button", onclick() { setSound(ownSound); leave(); } }, t().toDraft),
    h("button", { type: "button", onclick() {
      Object.assign(draft, { typed: "", policy: [], received: "", spoken: null });
      mode = "file"; ownSound = null; setSound(null); leave();
    } }, t().back)];
};

let result = null, resultJob = null, letterText = "";
async function compare(event) {
  view.querySelector(".error")?.remove();
  await busy(event.target, t().comparing, check);
}
async function check(mine) {
  const body = { ...read, lines: read.lines.filter(x => x.text.trim()), received, sample };
  const { job } = await call("api/check", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const done = await finish(job, mine);
  if (done) { result = done; resultJob = job; letterText = done.letter; show(results); }
}

const explain = text => h("details", { className: "how" }, h("summary", {}, t().how), h("p", {}, text));
function deadline() {
  const d = result.deadline;
  if (!d) return h("div", { className: "deadline late" }, h("b", {}, t().noWindow), t().noWindowHint);
  if (d.days_left === undefined) return h("div", { className: "deadline" }, h("b", {}, d.window_days), t().window(d.window_days));
  if (d.days_left < 0) return h("div", { className: "deadline late" }, h("b", {}, t().late), t().lateHint);
  return h("div", { className: "deadline" }, h("b", {}, d.days_left), h("strong", {}, t().left(d.days_left)), h("div", { className: "soft" }, t().until(day(d.last_day))),
    explain(t().deadlineHow(day(received), d.window_days, d.page)));
}
async function showPage(clause) {
  const canvas = h("canvas", { "aria-label": t().page(clause.page), role: "img" });
  const wait = h("p", { className: "wait", role: "status" }, t().opening);
  const sheet = h("div", { className: "sheet" }, wait, canvas);
  const box = h("dialog", { onclose: () => box.remove(), onclick: e => { if (e.target === box) box.close(); } },
    h("div", { className: "where" }, h("strong", {}, t().page(clause.page)), h("button", { type: "button", onclick: () => box.close() }, t().close)), sheet);
  document.body.append(box); box.showModal();
  try {
    await drawPage(canvas, clause.page, sheet.clientWidth, sample ? null : policyFile);
    wait.remove();
    if (clause.box) {
      const [x1, y1, x2, y2] = clause.box.map(n => n * 100);
      const mark = h("div", { className: "mark-box", style: `left:${x1}%;top:${y1}%;width:${x2 - x1}%;height:${y2 - y1}%` });
      sheet.append(mark); mark.scrollIntoView({ block: "center" });
    }
  } catch (error) { console.warn(error); sheet.replaceChildren(h("p", { className: "error" }, t().noPage)); }
}
// The quotes in the visitor's language. They arrive after the result and fill the places that translated() left for them.
const known = {};
async function translate() {
  if (lang === "en") return;
  const key = `${resultJob}/translations/${lang}`;
  try {
    // Each translation is shown as soon as it is ready.
    for (let found = known[key]; ; await new Promise(r => setTimeout(r, 2500))) {
      if (key !== `${resultJob}/translations/${lang}`) return;
      found ||= await call(`api/jobs/${key}`);
      if (key !== `${resultJob}/translations/${lang}`) return;
      view.querySelectorAll(".translated[hidden]").forEach(place => {
        const text = found.texts[place.dataset.quote];
        if (text) { place.append(h("small", {}, t().translated), text); place.hidden = false; }
      });
      if (found.done) { known[key] = found; return; }
      found = null;
    }
  } catch { /* the original words are still there */ }
}
function translated(quote) {
  const place = h("p", { className: "translated", hidden: true });
  place.dataset.quote = quote;
  return place;
}
/** The policy's side in a few words, where our code has the figure. */
function inShort(f) {
  const r = result.returns;
  if (f.verdict === "missing") return [t().bigMissing];
  if (f.verdict !== "differs") return null;
  if (f.check === "payment_years" && f.policy_years > 1) return [t().bigYears(f.policy_years), r && t().bigTotal(rupees(r.total_paid))];
  if (["return", "guaranteed"].includes(f.check) && r?.guaranteed) return [t().bigSure(rupees(r.guaranteed.amount))];
  return null;
}
function finding(f) {
  const p = f.promise, short = inShort(f);
  const big = short && h("p", { className: "big" }, short[0], short[1] && h("small", {}, short[1]));
  return h("article", { className: `finding ${f.verdict}` }, h("h3", {}, f.headline[lang]),
    h("div", { className: "pair" },
      h("div", { className: "said" },
        h("div", { className: "where" }, result.source === "recording" || result === tried ? t().said : t().recalled, playButton(p, result === tried && result.prepared ? `api/sample/call/${result.spoken}` : soundUrl) || (p.start !== null && h("span", {}, clock(p.start)))),
        h("blockquote", { className: p.quote.length < 90 ? "loud" : "" }, p.quote), lang === "en" ? result.spoken !== "en" && p.english !== p.quote && h("p", { className: "english" }, p.english) : translated(p.quote)),
      f.clause
        ? h("div", { className: "paper" }, h("div", { className: "where" }, t().signed, h("span", {}, t().page(f.clause.page))), big, h("blockquote", { className: "clause", lang: "en" }, f.clause.quote),
            translated(f.clause.quote),
            h("button", { type: "button", className: "see", onclick: () => showPage(f.clause) }, t().seePage))
        : h("div", { className: "empty" }, h("div", { className: "where" }, t().signed), big || (f.verdict === "missing" ? t().notFound : t().noClause))),
    h("p", { className: "why" }, t().why[f.verdict] || t().why[f.by]));
}
async function share() {
  const text = `Said vs Signed\n\n${result.summary[lang]}\n\n${location.origin}`;
  if (navigator.share) return navigator.share({ text }).catch(() => {});
  open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener");
}
function save(blob, name) {
  const url = URL.createObjectURL(blob);
  h("a", { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
/** One PDF with the promises, the clauses, the letter and the marked pages. A phone offers its share menu, a computer saves it. */
async function sendEvidence(event) {
  await busy(event.currentTarget, "", async () => {
    const body = new FormData();
    body.set("letter", letterText);
    if (!sample) policyFile.forEach(file => body.append("policy", file, file.name));
    const response = await fetch(`api/jobs/${resultJob}/evidence`, { method: "POST", body }).catch(() => { throw new Error(t().offline); });
    if (!response.ok) throw new Error(local((await response.json().catch(() => ({}))).detail) || t().offline);
    const file = new File([await response.blob()], "said-vs-signed.pdf", { type: "application/pdf" });
    if (matchMedia("(pointer: coarse)").matches && navigator.canShare?.({ files: [file] })) {
      try { return await navigator.share({ files: [file] }); } catch (error) { if (error.name === "AbortError") return; }
    }
    save(file, file.name);
  });
}
function returnsBlock() {
  const r = result.returns;
  if (!r) return null;
  const best = r.guaranteed || r.projected;
  return h("section", {}, h("h2", {}, t().money),
    h("p", {}, (r.guaranteed ? t().moneyLine : t().moneyLineP)(rupees(r.total_paid), rupees(best.amount), r.term_years)),
    h("div", { className: "rates" }, ["guaranteed", "projected"].filter(k => r[k]).map(k => h("div", {}, h("b", {}, `${r[k].yearly_return}%`), t()[k]))),
    h("p", { className: "soft", style: "margin-top:1rem" }, t().moneyHint),
    explain(t().returnsHow(rupees(best.amount), r.term_years, best.page)));
}
function results() {
  setTimeout(translate); // once the result is on the page
  setTimeout(getReady, 1500); // so that a policy page opens at once
  const bad = result.findings.filter(f => f.verdict === "differs" || f.verdict === "missing").length;
  const open = result.findings.filter(f => f.verdict === "differs" || f.verdict === "missing");
  const group = (verdict, title) => {
    const found = result.findings.filter(f => f.verdict === verdict);
    return found.length > 0 && h("details", { open: !bad || verdict === "not_sure" }, h("summary", {}, `${title} (${found.length})`), found.map(finding));
  };
  const unsure = result.findings.filter(f => f.verdict === "not_sure").length;
  const partly = result.pages_read < result.pages_total; // never an all-clear when some pages are unread
  const title = bad ? t().problems(bad) : partly && result.findings.length ? t().incomplete : unsure ? t().unsureTitle(unsure) : result.findings.length ? t().noProblems : t().noPromises;
  const area = h("textarea", { className: "letter", lang: "en", value: letterText, "aria-label": t().letter, oninput: e => { letterText = e.target.value; } });
  return [
    partly && h("p", { className: "notice unread", role: "status" }, title !== t().incomplete && h("strong", {}, `${t().incomplete}: `), t().pages(result.pages_read, result.pages_total)),
    h("section", { className: "top" }, h("h1", {}, title), deadline()),
    result.prepared && h("p", { className: "notice", style: "margin-top:1.5rem" }, t().prepared),
    (live || result.prepared) && h("div", { className: "actions" }, h("button", { type: "button", onclick(e) {
      const button = e.currentTarget;
      busy(button, "", async () => {
        const response = await fetch(`api/jobs/${resultJob}/voice/${lang}`);
        if (!response.ok) throw new Error(t().offline);
        player.pause();
        const spoken = h("audio", { controls: true, "aria-label": t().listen, src: URL.createObjectURL(await response.blob()) });
        button.replaceWith(spoken); // the browser's own player can pause, go back and change the speed
        spoken.focus(); await spoken.play().catch(() => {});
      });
    } }, t().listen),
      h("button", { type: "button", onclick: share }, t().share)),
    sample && soundUrl && h("section", { className: "whole" }, h("span", {}, t().wholeCall), h("audio", { controls: true, preload: "metadata", src: soundUrl })),
    result.deadline?.window_days < 30 && h("p", { className: "notice", style: "margin-top:1.5rem" }, t().newRule(result.deadline.window_days)),
    open.length > 0 && h("section", {}, h("h2", {}, t().findings), open.map(finding)),
    group("not_sure", t().unsure), group("agrees", t().matches),
    returnsBlock(),
    h("details", {}, h("summary", {}, t().proposal), h("p", {}, t().proposalHint),
      h("ul", { className: "ticks" }, t().proposalItems.map(item => h("li", {}, h("label", {}, h("input", { type: "checkbox" }), item))))),
    bad > 0 && h("details", {}, h("summary", {}, t().letter), h("p", {}, t().letterHint), area,
      h("div", { className: "actions" },
        h("button", { type: "button", async onclick(e) {
          const button = e.currentTarget;
          try { await navigator.clipboard.writeText(letterText); button.textContent = t().copied; } catch { area.select(); }
        } }, t().copy),
        h("button", { type: "button", onclick: () => save(new Blob([letterText], { type: "text/plain" }), "cancellation-letter.txt") }, t().download))),
    bad > 0 && h("section", { className: "send" }, h("h2", {}, t().evidence), h("p", {}, t().evidenceHint),
      h("div", { className: "actions" }, h("button", { type: "button", className: "main", onclick: sendEvidence }, "PDF ↓"))),
    h("div", { className: "actions" }, again()),
  ];
}

function speak(language) {
  lang = language;
  try { localStorage.setItem("lang", lang); } catch { /* storage is blocked */ }
  say(""); show(screen, false);
}
$("#lang").append(...Object.entries({ ...NAMES, en: "English" }).map(([code, name]) => h("option", { value: code, lang: code }, name)));
$("#lang").addEventListener("change", e => speak(e.target.value));
$("#english").addEventListener("click", () => speak("en"));
live = (await call("api/status").catch(() => ({ live: false }))).live;
show(start, false);
