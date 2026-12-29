import { drawPage, getReady } from "./page.js";
import { coverTool, filesToSend, sheetsFrom, thumb } from "./sheets.js";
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
let live = false, support = "", screen = start, mode = "file", sound = null, soundUrl = null, stopAt = null, run = 0;
const t = () => LANGUAGES[lang].text;

function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat(2).filter(c => c !== null && c !== undefined && c !== false));
  return node;
}
function show(next, focus = true) {
  stopTry();
  screen = next;
  document.documentElement.lang = lang;
  $("#lang").value = lang; $("#english").hidden = lang === "en";
  $("#foot").replaceChildren(help(), h("p", {}, t().about, " ", t().foot));
  view.replaceChildren(...next().filter(Boolean));
  if (focus) { view.focus({ preventScroll: true }); scrollTo(0, 0); }
}
const motion = () => matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
/** Fills the whole screen while the visitor waits. Without a text the screen comes back. */
const say = text => statusBox.replaceChildren(...text ? [
  h("div", { className: "wave", "aria-hidden": "true" }, [0, 1, 2, 3, 4, 5, 6].map(i => h("i", { style: `animation-delay:${-i * 0.27}s` }))),
  h("p", { className: "message" }, text)] : []);
const clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const rupees = n => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(n);
// Browsers often lack the month names of these two languages.
const MONTHS = { pa: "ਜਨਵਰੀ ਫ਼ਰਵਰੀ ਮਾਰਚ ਅਪ੍ਰੈਲ ਮਈ ਜੂਨ ਜੁਲਾਈ ਅਗਸਤ ਸਤੰਬਰ ਅਕਤੂਬਰ ਨਵੰਬਰ ਦਸੰਬਰ".split(" "),
  or: "ଜାନୁଆରୀ ଫେବୃଆରୀ ମାର୍ଚ୍ଚ ଅପ୍ରେଲ ମଇ ଜୁନ ଜୁଲାଇ ଅଗଷ୍ଟ ସେପ୍ଟେମ୍ବର ଅକ୍ଟୋବର ନଭେମ୍ବର ଡିସେମ୍ବର".split(" ") };
const day = iso => {
  const date = new Date(`${iso}T00:00:00`);
  return lang in MONTHS ? `${date.getDate()} ${MONTHS[lang][date.getMonth()]} ${date.getFullYear()}`
    : date.toLocaleDateString(`${lang}-IN-u-nu-latn`, { day: "numeric", month: "long", year: "numeric" });
};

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
  if (!list) statusBox.append(list = h("ul", { className: "work" }));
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
    if (statusBox.firstChild) showProgress(state.progress);
    await new Promise(r => setTimeout(r, wait));
  }
}
// message is a function, so that a visitor who changes the language while waiting still sees that we are working.
let waiting = null;
async function busy(button, message, work) {
  const mine = ++run;
  waiting = message;
  button.disabled = true; say(message?.());
  if (message) scrollTo(0, 0);
  try { await work(mine); if (mine === run) say(waiting = ""); }
  catch (error) { if (mine === run) { say(waiting = ""); fail(error.message, button); } }
  finally { button.disabled = false; }
}
function fail(message, button) {
  view.querySelector(".error")?.remove();
  // Beside the button that was pressed. The recorder's own row may be hidden, so otherwise take the last visible one.
  const row = button?.closest(".own, .actions, .turn") || button?.closest(".chips") || [...view.querySelectorAll(".actions")].filter(x => x.offsetParent).at(-1);
  const error = h("p", { className: "error", role: "alert" }, message);
  row.before(error); error.scrollIntoView({ block: "center" });
}

// One promise against the sample policy.
let chips = {}, own = "", tried = null, answer = null;
async function ask(button, fields) {
  view.querySelector(".error")?.remove();
  answer?.replaceChildren();
  await busy(button, null, async mine => {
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
  answer.replaceChildren(h("p", { className: "notice yours" }, h("strong", {}, t().notYours)), ...tried.findings.length ? tried.findings.map(finding) : [h("p", { className: "waiting" }, t().noPromises)]);
  answer.scrollIntoView({ block: "start", behavior: motion() });
}
function tryBox() {
  const list = h("div", { className: "chips" });
  const language = lang;
  answer = h("div", { className: "answer", "aria-live": "polite" });
  const fill = promises => list.replaceChildren(...promises.map(p =>
    h("button", { type: "button", onclick(e) {
      list.querySelector("[aria-pressed=true]")?.removeAttribute("aria-pressed");
      own = ""; e.currentTarget.setAttribute("aria-pressed", "true"); ask(e.currentTarget, { promise: p.id });
    } }, p.quote)));
  if (chips[language]) fill(chips[language]);
  else call(`api/sample/promises/${language}`).then(found => { chips[language] = found; fill(found); fillScene(); }).catch(() => {});
  const text = h("input", { type: "text", value: own, maxLength: 300, "aria-label": t().tryOwn, placeholder: t().tryOwn, oninput: e => { own = e.target.value; } });
  const mic = recordButton(file => ask(mic, { audio: file }), 28);
  const form = h("form", { className: "own", noValidate: true, onsubmit(e) {
    e.preventDefault();
    if (own.trim()) ask(e.submitter || form.querySelector("[type=submit]"), { typed: own }); else text.focus();
  } }, text, h("button", { type: "submit" }, t().tryGo), mic);
  if (tried) setTimeout(() => { if (answer.isConnected) { showAnswer(); translate(); } });
  return h("section", { className: "try" }, h("h2", {}, t().tryTitle), h("p", {}, t().tryHint), list, live && form, live && h("p", { className: "goes" }, t().goesTo), answer);
}
// The microphone never stays on after the visitor has left the place where they pressed the button.
let stopTry = () => {};
addEventListener("pagehide", () => { stopTry(); stopRecorder(); });
document.addEventListener("visibilitychange", () => { if (document.hidden) { stopTry(); if (media?.state === "recording") media.stop(); } });
/** A button that records until it is pressed again, or for at most so many seconds. */
function recordButton(done, longest) {
  let recorder = null;
  const button = h("button", { type: "button", async onclick() {
    if (recorder) return recorder.stop();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!button.isConnected) return stream.getTracks().forEach(x => x.stop()); // they left while the browser asked
      const parts = [];
      recorder = new MediaRecorder(stream);
      stopTry = () => { if (recorder) { recorder.onstop = null; recorder.stop(); recorder = null; } clearTimeout(timer); stream.getTracks().forEach(x => x.stop()); button.textContent = t().record; button.classList.remove("on"); stopTry = () => {}; };
      const timer = setTimeout(() => recorder?.stop(), longest * 1000);
      recorder.ondataavailable = e => parts.push(e.data);
      recorder.onstop = () => {
        clearTimeout(timer); stream.getTracks().forEach(x => x.stop());
        const type = recorder.mimeType, kind = ["mp4", "ogg"].find(x => type.includes(x)) || "webm";
        recorder = null; stopTry = () => {}; button.textContent = t().record; button.classList.remove("on");
        if (button.isConnected) done(new File(parts, `promise.${kind}`, { type }));
      };
      recorder.start(); button.textContent = t().stop; button.classList.add("on");
    } catch { fail(t().mic); }
  } }, t().record);
  return button;
}

/** On the first screen: a promise, corrected with the red pen. */
const scene = () => h("div", { className: "scene", "aria-hidden": "true" }, h("small", {}, t().said), h("span", { id: "scene" }, "…"), h("small", {}, t().signed), h("div", { className: "stamp" }, t().bigYears(10)),
  h("p", { className: "clause", lang: "en" }, "The premium of Rs. 1,00,000 is payable ", h("mark", {}, "yearly"), ", at the start of each policy year, for the full premium payment term of ", h("mark", {}, "10 years"), "."));
function fillScene() {
  const place = $("#scene"), first = chips[lang]?.[0]?.quote;
  if (place && first) place.textContent = `“${first.split(/(?<=[.।])\s/)[0]}”`;
}
function start() {
  setTimeout(fillScene);
  return [h("section", { className: "hero" },
    h("h1", {}, t().title), scene(), h("p", {}, t().intro),
      h("div", { className: "actions" },
        h("button", { type: "button", className: live ? "main" : "", onclick() { step = 1; show(steps); } }, t().own),
        h("button", { type: "button", className: live ? "" : "main", onclick: trySample }, t().sample)),
      h("p", { className: "hint" }, t().sampleHint)), tryBox()];
}

// Checking your own policy, in three steps.
const empty = () => ({ typed: "", sheets: [], received: "", spoken: null, agreed: false });
const draft = empty();
let step = 1;
const go = to => { stopRecorder(); step = to; show(steps); };
const hasSaid = () => mode === "type" ? draft.typed.trim() : sound;
function saidStep() {
  const modes = h("div", { className: "modes" }, ["file", "speak", "type"].map(m =>
    h("button", { type: "button", "aria-pressed": String(m === mode), onclick() { if (m !== mode) { stopRecorder(); setSound(null); mode = m; show(steps, false); } } }, t()[m])));
  const spoken = h("label", {}, h("span", {}, t().spoken),
    h("select", { onchange: e => { draft.spoken = e.target.value; } },
      Object.entries({ ...NAMES, en: "English" }).map(([code, name]) => h("option", { value: code, lang: code, selected: code === (draft.spoken || lang) }, name))));
  return [modes,
    mode !== "type" && spoken,
    mode === "file" && h("label", {}, h("span", {}, t().recording),
      h("input", { type: "file", accept: "audio/*,.m4a,.amr,.opus,.mp4", onchange: e => { setSound(e.target.files[0] || null); show(steps, false); } }), h("small", {}, t().audioLimit)),
    mode === "speak" && h("div", {}, h("p", { style: "margin-top:1.5rem" }, t().speakHint), h("p", { className: "goes soft" }, t().goesTo), recorder()),
    mode !== "type" && sound && h("div", { className: "whole" }, h("span", {}, mode === "file" ? sound.name : t().recorded), h("audio", { controls: true, preload: "metadata", src: soundUrl })),
    mode === "type" && h("label", {}, h("span", {}, t().typed), h("textarea", { rows: 5, value: draft.typed, maxLength: 20000, oninput: e => { draft.typed = e.target.value; } }))];
}
async function addPages(input) {
  const files = [...input.files];
  view.querySelector(".error")?.remove();
  input.disabled = true;
  try {
    for (const file of files) {
      const more = await sheetsFrom(file).catch(() => { throw new Error(file.type.startsWith("image/") ? t().badPhoto : local("We could not open this PDF. If it has a password, remove it first.")); });
      if (draft.sheets.length + more.length > 100) throw new Error(local("The policy must have between 1 and 100 pages."));
      draft.sheets.push(...more);
    }
    show(steps, false);
  } catch (error) { show(steps, false); fail(error.message); }
}
function hideDetails(sheet) {
  const canvas = h("canvas", { "aria-label": t().cover });
  const box = h("dialog", { className: "cover", onclose() { box.remove(); show(steps, false); } }, h("div", { className: "where" }, h("strong", {}, t().cover)),
    h("p", {}, t().coverHint), h("div", { className: "actions" }), canvas);
  const undo = h("button", { type: "button", disabled: true }, t().undo);
  box.querySelector(".actions").append(h("button", { type: "button", className: "main", onclick: () => box.close() }, t().done), undo);
  document.body.append(box); box.showModal();
  const changed = () => { undo.disabled = !sheet.covers.length; sheet.url = null; };
  coverTool(canvas, sheet, changed).then(back => { undo.onclick = back; undo.disabled = !sheet.covers.length; }).catch(() => box.close());
}
async function drawThumbs(list) {
  // One at a time, and only while this list is on the screen: a policy can have a hundred pages.
  for (const [i, sheet] of [...draft.sheets].entries()) {
    if (!list.isConnected) return;
    const place = list.children[i].querySelector("img");
    try { place.src = sheet.url || await thumb(sheet); } catch { /* the page number is still there */ }
  }
}
function signedStep() {
  const all = draft.sheets, move = (i, by) => { all.splice(i + by, 0, ...all.splice(i, 1)); show(steps, false); };
  const list = h("ol", { className: "pages" }, all.map((sheet, i) => h("li", {},
    h("button", { type: "button", className: "thumb", "aria-label": `${t().page(i + 1)}: ${t().cover}`, onclick: () => hideDetails(sheet) }, h("img", { alt: "" })),
    h("div", { className: "tools" },
      h("button", { type: "button", disabled: !i, "aria-label": `${t().earlier}: ${i + 1}`, title: t().earlier, onclick: () => move(i, -1) }, "←"),
      h("strong", {}, i + 1),
      h("button", { type: "button", disabled: i === all.length - 1, "aria-label": `${t().later}: ${i + 1}`, title: t().later, onclick: () => move(i, 1) }, "→")),
    h("button", { type: "button", className: "hide", onclick: () => hideDetails(sheet) }, t().cover),
    h("button", { type: "button", className: "hide link", "aria-label": `${t().remove}: ${i + 1}`, onclick() { all.splice(i, 1); show(steps, false); } }, t().remove))));
  setTimeout(() => drawThumbs(list));
  return [h("label", { style: "margin-top:0" }, h("span", {}, all.length ? t().addPages : t().pdf),
      h("input", { type: "file", accept: "application/pdf,.pdf,image/*", multiple: true, onchange: e => addPages(e.target) }), h("small", {}, t().photos, " ", t().pdfLimit)),
    all.length > 0 && h("h2", { style: "margin-top:1.75rem" }, t().pageCount(all.length)), all.length > 0 && h("p", { className: "soft" }, t().coverWhy), all.length > 0 && list,
    h("label", {}, h("span", {}, t().received), h("input", { type: "date", value: draft.received, onchange: e => { draft.received = e.target.value; } }), h("small", {}, t().receivedHint))];
}
function readyStep() {
  const row = (name, value, to) => h("li", {}, h("div", {}, h("b", {}, name), value), h("button", { type: "button", className: "link", onclick: () => go(to) }, t().change));
  return [h("ul", { className: "recap" },
      row(t().said, mode === "type" ? draft.typed.trim().slice(0, 120) : mode === "speak" ? t().recorded : sound?.name, 1),
      row(t().signed, t().pageCount(draft.sheets.length), 2),
      draft.received && row(t().receivedShort, day(draft.received), 2)),
    h("section", { className: "privacy" }, h("h3", {}, t().privacy), h("ul", {}, t().privacyItems.map(item => h("li", {}, item))),
      link("https://www.sarvam.ai/privacy-policy", t().privacyLink)),
    h("label", { className: "consent" }, h("input", { type: "checkbox", checked: draft.agreed, onchange: e => { draft.agreed = e.target.checked; } }), h("div", {}, t().consent)),
    !live && h("p", { className: "notice" }, t().noKey)];
}
function steps() {
  const names = [t().said, t().signed, t().ready], next = () => {
    if (step === 1 && !hasSaid()) return fail(t().needSaid);
    if (step === 2 && !draft.sheets.length) return fail(t().needPdf);
    go(step + 1);
  };
  return [h("section", { className: "ask" }, h("h1", {}, names[step - 1]),
      h("ol", { className: "steps" }, names.map((name, i) => h("li", { className: i < step - 1 ? "past" : "", ...i === step - 1 && { "aria-current": "step" } }, `${i + 1}. `, h("span", {}, name))))),
    h("form", { className: "step", noValidate: true, onsubmit(e) { e.preventDefault(); if (step < 3) next(); else submit(e); } },
      [saidStep, signedStep, readyStep][step - 1](),
      h("div", { className: "actions" },
        h("button", { type: "submit", className: "main", disabled: step === 3 && !live }, step < 3 ? t().next : t().check),
        h("button", { type: "button", onclick: () => step > 1 ? go(step - 1) : (stopRecorder(), show(start)) }, t().prev)))];
}

const link = (href, text) => h("a", { href, target: "_blank", rel: "noopener" }, text);
const help = () => h("details", {}, h("summary", {}, t().help),
  h("p", {}, t().helpPolicy, " ", link("https://bimabharosa.irdai.gov.in/", "Bima Bharosa")),
  support ? h("p", {}, t().helpMail, " ", link(support.includes("@") ? `mailto:${support}` : support, support.replace(/^https:\/\//, "")))
    : h("p", {}, t().helpApp, " ", link("https://github.com/MohanManideep/Said-vs-signed/issues", t().helpLink)));

let media = null;
function stopRecorder() { if (media?.state === "recording") { media.onstop = null; media.stop(); media.stream.getTracks().forEach(x => x.stop()); } media = null; }
function recorder() {
  const on = media?.state === "recording";
  return h("div", { className: "actions" },
    h("button", { type: "button", async onclick() {
      if (media?.state === "recording") return media.stop();
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (screen !== steps || step !== 1 || mode !== "speak") return stream.getTracks().forEach(x => x.stop());
        const parts = [];
        media = new MediaRecorder(stream);
        media.ondataavailable = e => parts.push(e.data);
        media.onstop = () => {
          stream.getTracks().forEach(x => x.stop());
          const kind = media.mimeType.includes("mp4") ? "mp4" : media.mimeType.includes("ogg") ? "ogg" : "webm";
          setSound(new File(parts, `retelling.${kind}`, { type: media.mimeType })); media = null; show(steps, false);
        };
        setSound(null); media.start(); show(steps, false);
      } catch { fail(t().mic); }
    }, className: on ? "on" : "main" }, on ? t().stop : t().record));
}

let read = null, received = null, sample = false, policyFile = null;
async function submit(event) {
  event.preventDefault();
  if (!hasSaid()) return fail(t().needSaid);
  if (!draft.sheets.length) return fail(t().needPdf);
  if (!draft.agreed) return fail(t().needConsent);
  view.querySelector(".error")?.remove();
  const body = new FormData();
  let chosen;
  body.set("source", mode === "file" ? "recording" : "retelling");
  body.set("spoken", draft.spoken || lang);
  if (mode === "type") body.set("typed", draft.typed); else body.set("audio", sound);
  await busy(event.submitter || view.querySelector("[type=submit]"), () => t().reading, async mine => {
    try { chosen = await filesToSend(draft.sheets); } catch { throw new Error(t().badPhoto); }
    chosen.forEach(file => body.append("policy", file, file.name));
    const { job } = await call("api/read", { method: "POST", body });
    const result = await finish(job, mine);
    if (result) { read = result; received = draft.received || null; sample = false; policyFile = chosen; show(review); }
  });
}
async function trySample(event) {
  await busy(event.target, null, async mine => {
    const [data, heard] = await Promise.all([call(`api/sample?language=${lang}`), fetch(`api/sample/call/${lang}`).then(r => r.ok ? r.blob() : null).catch(() => null)]);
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
  return [h("section", { className: "ask" }, h("h1", {}, t().review), h("p", { style: "margin-top:.6rem" }, t().reviewIntro)), h("section", { className: "band" },
    h("ol", { className: "lines" }, read.lines.map(line => h("li", { className: line.speaker === read.lines[0].speaker ? "agent" : "" },
      h("div", { className: "soft" }, who(line), " ", playButton(line) || (line.start !== null && line.start !== undefined ? clock(line.start) : "")),
      h("textarea", { rows: 1, value: line.text, maxLength: 5000, "aria-label": `${who(line)} ${line.start ?? ""}`, oninput: e => { line.text = e.target.value; } })))),
    h("div", { className: "actions" }, h("button", { type: "button", className: "main", onclick: compare }, t().compare), again()))];
}
// "Start again" clears everything. After the sample, the visitor can also go back to what they had filled in.
let ownSound = null;
const again = () => {
  const leave = () => { run++; say(waiting = ""); tried = null; own = ""; read = received = policyFile = null; show(start); };
  const filled = sample && (ownSound || draft.typed.trim() || draft.sheets.length || draft.received);
  return [filled && h("button", { type: "button", onclick() { setSound(ownSound); leave(); show(steps); } }, t().toDraft),
    h("button", { type: "button", onclick() {
      Object.assign(draft, empty()); step = 1;
      mode = "file"; ownSound = null; setSound(null); leave();
    } }, t().back)];
};

let result = null, resultJob = null, letterText = "";
async function compare(event) {
  view.querySelector(".error")?.remove();
  if (!read.lines.some(line => line.text.trim())) return fail(t().needSaid);
  await busy(event.target, () => `${t().comparing} ${t().waitNote}`, check);
}
async function check(mine) {
  const body = { ...read, lines: read.lines.filter(x => x.text.trim()), received, sample };
  const { job } = await call("api/check", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const done = await finish(job, mine);
  if (done) { result = done; resultJob = job; letterText = done.letter; shown = 0; show(results); }
}

const explain = text => h("details", { className: "how" }, h("summary", {}, t().how), h("p", {}, text));
function deadline() {
  const d = result.deadline;
  const words = (title, text) => h("div", { className: "calendar words" }, h("b", {}, title), h("div", { className: "text" }, text));
  if (!d) return words(t().noWindow, t().noWindowHint);
  if (d.days_left < 0) return words(t().late, t().lateHint);
  if (d.days_left === undefined) return h("div", { className: "calendar" }, h("b", {}, d.window_days), h("div", { className: "text" }, t().window(d.window_days)));
  return h("div", { className: "calendar" }, h("b", {}, d.days_left), h("div", { className: "text" }, h("strong", {}, t().left(d.days_left)), h("br"), t().until(day(d.last_day))),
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
/** The clause, with the figures that settle it marked. */
function marked(f) {
  const sure = result.returns?.guaranteed, figures = f.verdict !== "differs" ? [] : f.policy_years ? [`${f.policy_years} years`, "yearly", "monthly"]
    : ["return", "guaranteed"].includes(f.check) && sure ? [rupees(sure.amount).slice(1), "not guaranteed"] : [];
  const parts = figures.length ? f.clause.quote.split(new RegExp(`(${figures.join("|")})`)) : [f.clause.quote];
  return parts.map((part, i) => i % 2 ? h("mark", {}, part) : part);
}
function finding(f) {
  const p = f.promise, short = inShort(f), quick = result === tried;
  const url = quick && result.prepared ? `api/sample/call/${result.spoken}` : soundUrl;
  return h("article", { className: `finding ${f.verdict}` }, h("h3", {}, f.headline[lang]),
    h("div", { className: "pair" },
      h("div", { className: "bubble" },
        h("div", { className: "where" }, result.source === "recording" || quick ? t().said : t().recalled, playButton(p, url) || (p.start !== null && h("span", {}, clock(p.start)))),
        h("blockquote", { className: p.quote.length < 110 ? "" : "long" }, p.quote), lang === "en" ? result.spoken !== "en" && p.english !== p.quote && h("p", { className: "english" }, p.english) : translated(p.quote)),
      h("div", { className: "sheet-paper" }, h("div", { className: "where" }, quick ? t().samplePolicy : t().signed, f.clause && h("span", {}, t().page(f.clause.page))),
        short && h("div", { className: "stamp" }, h("span", {}, short[0], short[1] && h("small", {}, short[1]))),
        f.clause ? [h("blockquote", { className: "clause", lang: "en" }, marked(f)), translated(f.clause.quote),
          h("button", { type: "button", className: "see", onclick: () => showPage(f.clause) }, t().seePage)]
          : h("p", {}, f.verdict === "missing" ? t().notFound : t().noClause))),
    h("p", { className: "why" }, t().why[f.verdict] || t().why[f.by]));
}
async function share() {
  const text = `Said vs Signed\n\n${sample ? `${t().sampleShare}\n\n` : ""}${result.summary[lang]}\n\n${location.origin}`;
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
  view.querySelector(".error")?.remove();
  const button = event.currentTarget, stop = new AbortController(), timer = setTimeout(() => stop.abort(), 90000);
  button.textContent = t().making; button.setAttribute("aria-busy", "true");
  let made = false;
  await busy(button, null, async () => {
    const body = new FormData();
    body.set("letter", letterText); body.set("language", lang);
    if (!sample) policyFile.forEach(file => body.append("policy", file, file.name));
    const response = await fetch(`api/jobs/${resultJob}/evidence`, { method: "POST", body, signal: stop.signal }).catch(() => { throw new Error(t().offline); });
    if (!response.ok) throw new Error(local((await response.json().catch(() => ({}))).detail) || t().offline);
    const file = new File([await response.blob().catch(() => { throw new Error(t().offline); })], "said-vs-signed.pdf", { type: "application/pdf" });
    made = true;
    if (matchMedia("(pointer: coarse)").matches && navigator.canShare?.({ files: [file] })) {
      try { return await navigator.share({ files: [file] }); } catch (error) { if (error.name === "AbortError") return; }
    }
    save(file, file.name);
  });
  clearTimeout(timer); button.removeAttribute("aria-busy"); button.textContent = made ? "PDF ↓" : t().retry;
}
function returnsBlock() {
  const r = result.returns, missing = result.returns_missing || [];
  if (!r) {
    const names = missing.map(name => t().moneyNames[name]).filter(Boolean);
    return missing.length ? h("section", { className: "band" }, h("h2", {}, t().money), names.length
      ? [h("p", { style: "margin-top:.6rem" }, t().moneyMissing), h("ul", { className: "plain" }, names.map(name => h("li", {}, name))), h("p", { className: "soft" }, t().moneyLook)]
      : h("p", { style: "margin-top:.6rem" }, missing[0] === "early" ? t().moneyEarly : t().moneyUnclear)) : null;
  }
  const best = r.guaranteed || r.projected, most = Math.max(r.total_paid, r.guaranteed?.amount || 0, r.projected?.amount || 0);
  const bar = (name, amount, kind, rate) => h("div", { className: kind }, h("span", {}, name, h("b", {}, rupees(amount))), h("i", { style: `width:${amount / most * 100}%` }), rate && h("small", {}, `${rate}% ${t().aYear}`));
  return h("section", { className: "band" }, h("h2", {}, t().money),
    h("p", { style: "margin-top:.6rem" }, (r.guaranteed ? t().moneyLine : t().moneyLineP)(rupees(r.total_paid), rupees(best.amount), r.term_years)),
    h("div", { className: "bars" }, bar(t().barPaid, r.total_paid, "paid"), r.guaranteed && bar(t().barSure, r.guaranteed.amount, "sure", r.guaranteed.yearly_return),
      r.projected && bar(t().barHope, r.projected.amount, "hope", r.projected.yearly_return)),
    h("p", { className: "soft" }, t().moneyHint),
    explain(t().returnsHow(rupees(best.amount), r.term_years, best.page)));
}
/** One promise at a time, with a button for each. All of them are on the page, so translations reach the hidden ones too. */
let shown = 0;
function deck() {
  const all = result.findings;
  shown = Math.min(shown, all.length - 1);
  const cards = all.map(finding), picks = all.map((f, i) => h("li", {}, h("button", { type: "button", className: f.verdict, title: f.headline[lang], "aria-label": `${i + 1}. ${f.headline[lang]}`, onclick: () => turn(i) })));
  const count = h("strong", { "aria-live": "polite" });
  const prev = h("button", { type: "button", onclick: () => turn(shown - 1, true) }, "←"), next = h("button", { type: "button", className: "main", onclick: () => turn(shown + 1, true) }, t().nextPromise);
  prev.setAttribute("aria-label", t().prev);
  function turn(to, up) {
    player.pause(); shown = to;
    cards.forEach((card, i) => { card.hidden = i !== to; });
    picks.forEach((pick, i) => pick.firstChild.setAttribute("aria-current", String(i === to)));
    count.textContent = t().promiseOf(to + 1, all.length);
    prev.disabled = !to; next.disabled = to === all.length - 1;
    if (up) section.scrollIntoView({ behavior: motion() });
  }
  const section = h("section", { className: "band deck" }, h("h2", {}, t().findings), h("ol", { className: "picks" }, picks), cards,
    all.length > 1 && h("div", { className: "turn" }, prev, count, next));
  turn(shown);
  return section;
}
function letterBox() {
  const area = h("textarea", { className: "letter", lang: "en", value: letterText, "aria-label": t().letter, oninput: e => { letterText = e.target.value; } });
  const mine = lang !== "en" && result.letters?.[lang];
  return h("details", {}, h("summary", {}, t().letter), h("p", {}, t().letterHint),
    mine && h("details", { className: "how", ontoggle(e) {
      // By now the clauses may have been translated.
      const texts = known[`${resultJob}/translations/${lang}`]?.texts || {};
      e.target.querySelector("p").textContent = Object.entries(texts).reduce((text, [from, to]) => text.replaceAll(from, to), mine);
    } }, h("summary", {}, t().letterMine), h("p", { style: "white-space:pre-wrap" }, mine)),
    area, h("div", { className: "actions" },
      h("button", { type: "button", async onclick(e) {
        const button = e.currentTarget;
        try { await navigator.clipboard.writeText(letterText); button.textContent = t().copied; } catch { area.select(); }
      } }, t().copy),
      h("button", { type: "button", onclick: () => save(new Blob([letterText], { type: "text/plain" }), "cancellation-letter.txt") }, t().download)));
}
function results() {
  setTimeout(translate); // once the result is on the page
  setTimeout(getReady, 1500); // so that a policy page opens at once
  const count = verdict => result.findings.filter(f => f.verdict === verdict).length;
  const bad = count("differs") + count("missing"), unsure = count("not_sure");
  const partly = result.pages_read < result.pages_total; // never an all-clear when some pages are unread
  const title = bad ? t().problems(bad) : partly && result.findings.length ? t().incomplete : unsure ? t().unsureTitle(unsure) : result.findings.length ? t().noProblems : t().noPromises;
  return [
    h("section", { className: "top" }, h("div", {},
      partly && h("p", { className: "notice unread", role: "status" }, title !== t().incomplete && h("strong", {}, `${t().incomplete}: `), t().pages(result.pages_read, result.pages_total)),
      h("h1", {}, title), result.findings.length > 0 && h("ul", { className: "tally" }, Object.entries(t().tally).map(([verdict, name]) =>
        h("li", { className: `${verdict}${count(verdict) ? "" : " none"}` }, h("b", {}, count(verdict)), " ", name))), deadline()), h("div", {},
        (live || result.prepared) && h("div", { className: "actions" }, h("button", { type: "button", onclick(e) {
          const button = e.currentTarget;
          busy(button, null, async () => {
            const response = await fetch(`api/jobs/${resultJob}/voice/${lang}`);
            if (!response.ok) throw new Error(t().offline);
            player.pause();
            const spoken = h("audio", { controls: true, "aria-label": t().listen, src: URL.createObjectURL(await response.blob()) });
            button.replaceWith(spoken); // the browser's own player can pause, go back and change the speed
            spoken.focus(); await spoken.play().catch(() => {});
          });
        } }, t().listen), h("button", { type: "button", onclick: share }, t().share)),
        sample && soundUrl && h("div", { className: "whole" }, h("span", {}, t().wholeCall), h("audio", { controls: true, preload: "metadata", src: soundUrl })),
      result.prepared && h("p", { className: "notice" }, t().prepared),
      result.deadline?.window_days < 30 && h("p", { className: "notice" }, t().newRule(result.deadline.window_days)))),
    result.findings.length > 0 && deck(),
    returnsBlock(),
    h("section", { className: "band todo" }, h("h2", {}, t().todo),
      bad > 0 && h("div", { className: "send" }, h("h3", {}, t().evidence), h("p", { style: "margin-top:.4rem" }, t().evidenceHint),
        h("div", { className: "actions" }, h("button", { type: "button", className: "main", onclick: sendEvidence }, "PDF ↓"))),
      bad > 0 && letterBox(),
      h("details", {}, h("summary", {}, t().proposal), h("p", {}, t().proposalHint),
        h("ul", { className: "ticks" }, t().proposalItems.map(item => h("li", {}, h("label", {}, h("input", { type: "checkbox" }), item))))),
      h("div", { className: "actions" }, again())),
  ];
}

function speak(language) {
  lang = language;
  try { localStorage.setItem("lang", lang); } catch { /* storage is blocked */ }
  say(waiting ? waiting() : ""); show(screen, false);
}
$("#lang").append(...Object.entries({ ...NAMES, en: "English" }).map(([code, name]) => h("option", { value: code, lang: code }, name)));
$("#lang").addEventListener("change", e => speak(e.target.value));
$("#english").addEventListener("click", () => speak("en"));
({ live, support = "" } = await call("api/status").catch(() => ({ live: false })));
show(start, false);
