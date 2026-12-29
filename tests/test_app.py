import copy
import io
import re
import time
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import checks, evidence, letters, main, money, samples, sarvam_api, wording, words
from app.prompts import LANGUAGE_NAMES
from app.text import SCRIPTS, numbers, passages, pieces, written_in

TODAY = date(2026, 12, 24)


@pytest.fixture
def answers():
    return copy.deepcopy(samples._load("te/answers.json"))


def replies(answers):
    """Play back the saved answers. A question that was never asked gets no usable answer."""
    return lambda name, *_, think=False: answers.get(name)


def run(answers, pages=None, labels=("agent", "buyer"), **options):
    args = {"source": "recording", "received": date(2026, 12, 20), "today": TODAY} | options
    names = dict(zip(("agent", "buyer"), labels, strict=True))
    lines = [line | {"speaker": names[line["speaker"]]} for line in samples.conversation()]
    return checks.run(replies(answers), lines, pages or samples.pages(), **args)


def by_promise(result):
    return {f["promise"]["id"]: f for f in result["findings"]}


def test_sample_finds_every_planted_problem_and_the_true_promise(answers):
    result = run(answers)
    assert {k: f["verdict"] for k, f in by_promise(result).items()} == {
        1: "differs", 2: "differs", 3: "differs", 4: "missing", 5: "agrees"}
    assert result["findings"][0]["verdict"] == "missing"
    assert result["deadline"]["days_left"] == 26
    assert result["returns"]["guaranteed"]["yearly_return"] == 1.2
    assert result["returns"]["projected"]["yearly_return"] == 4.5


def lines_of(answers, first):
    return [x for reading in (1, 2, 3) for x in answers[f"promises:{first}:{reading}"]["lines"]]


def test_invented_line_is_dropped(answers):
    for item in lines_of(answers, 1):
        item["line"] += 90
    assert len(run(answers)["findings"]) == 3


def test_one_reading_of_three_is_enough_to_find_a_promise_but_not_to_accuse(answers):
    for item in answers["promises:7:1"]["lines"] + answers["promises:7:2"]["lines"]:
        item["kind"] = "small_talk"
    verdicts = {k: f["verdict"] for k, f in by_promise(run(answers)).items()}
    assert verdicts == {1: "differs", 2: "differs", 3: "not_sure", 4: "not_sure", 5: "agrees"}


def test_what_the_seller_only_hoped_is_no_reason_to_accuse(answers):
    for item in lines_of(answers, 7):
        item["firm"] = "no"
    assert not {"differs", "missing"} & {f["verdict"] for k, f in by_promise(run(answers)).items() if k > 2}


def test_buyer_lines_count_only_in_a_retelling(answers):
    for item in lines_of(answers, 1):
        item["who"] = "buyer"
    assert len(run(answers)["findings"]) == 5  # the labels name the seller, whatever a reading says
    assert len(run(answers, labels=("", ""))["findings"]) == 3
    assert len(run(answers | {"seller": {"seller": "0"}}, labels=("0", "1"))["findings"]) == 5
    assert len(run(answers | {"seller": {"seller": "unsure"}}, labels=("0", "1"))["findings"]) == 3
    assert len(run(answers, source="retelling")["findings"]) >= 5


def test_clause_number_that_does_not_exist_is_never_an_accusation(answers):
    answers["match:3:1"].update(best=99, passages=[0, -1])
    answers["match:3:2"], answers["recheck:3"] = answers["match:3:1"], {"found": "yes", "passage": 99}
    finding = by_promise(run(answers))[3]
    assert (finding["verdict"], finding["clause"]) == ("not_sure", None)


def test_unread_page_means_a_promise_cannot_be_called_missing(answers):
    pages = samples.pages()
    pages[5] = {"page": 6, "ok": False, "blocks": []}
    result = run(answers, pages)
    assert by_promise(result)[4]["verdict"] == "not_sure"
    assert (result["pages_read"], result["pages_total"]) == (5, 6)


def test_last_search_can_overturn_missing(answers):
    answers["recheck:4"] = {"found": "yes", "passage": 37}
    finding = by_promise(run(answers))[4]
    assert finding["verdict"] == "not_sure" and finding["clause"]["page"] == 6


def test_missing_needs_a_real_promise(answers):
    answers["is_promise:4"] = {"promise": "no"}
    assert 4 not in by_promise(run(answers))


@pytest.mark.parametrize("reply", [
    {"relation": "supports", "passage": 1}, {"relation": "contradicts", "passage": 99}, {"relation": "contradicts", "passage": None}])
def test_doubtful_second_look_removes_the_accusation(answers, reply):
    answers["second_look:2:1"] = reply
    # Even if the next reading accuses again.
    answers["match:2:2"], answers["second_look:2:2"] = answers["match:2:1"], {"relation": "contradicts", "passage": 20}
    assert by_promise(run(answers))[2]["verdict"] == "not_sure"


def test_no_usable_answer_is_never_an_accusation(answers):
    answers["match:3:1"] = answers["match:3:2"] = answers["recheck:4"] = None
    findings = by_promise(run(answers))
    assert findings[3]["verdict"] == findings[4]["verdict"] == "not_sure"
    answers["promises:7:1"] = answers["promises:7:2"] = answers["promises:7:3"] = None
    with pytest.raises(checks.CannotCheck):
        run(answers)


def test_unusable_reply_is_tried_twice(monkeypatch):
    from types import SimpleNamespace as Obj

    replies_left = ['{"a": ', '{"b": 1}', '{"a": 1}', '{"a": 2}']

    def complete(**_):
        return Obj(choices=[Obj(message=Obj(content=replies_left.pop(0)))])

    monkeypatch.delenv("SVS_CACHE_DIR", raising=False)
    monkeypatch.setattr(sarvam_api, "_client", lambda: Obj(chat=Obj(completions_v2=complete)))
    assert sarvam_api.ask("x", "s", "u", {"required": ["a"]}) is None
    assert sarvam_api.ask("x", "s", "u", {"required": ["a"]}, think=True) == {"a": 1}


def test_waits_when_sarvam_is_busy(monkeypatch):
    from sarvamai.core.api_error import ApiError

    waits, codes = [], [429, 429]

    def call():
        if codes:
            raise ApiError(status_code=codes.pop(0))
        return "done"

    monkeypatch.setattr(sarvam_api.time, "sleep", waits.append)
    assert sarvam_api._patiently(call) == "done" and len(waits) == 2
    codes[:] = [500]
    with pytest.raises(ApiError):
        sarvam_api._patiently(call)
    codes[:] = [403]
    with pytest.raises(sarvam_api.SarvamError, match="key"):
        sarvam_api._patiently(call)


def test_key_pasted_with_extra_characters(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", ' "abc"\n')
    assert sarvam_api._key() == "abc"
    monkeypatch.setenv("SARVAM_API_KEY", " \n")
    assert not sarvam_api.has_key()


def test_code_compares_payment_years(answers):
    answers["match:1:1"] = answers["match:1:2"] = None  # the model is not asked
    for years, verdict in ((10, "agrees"), (1, "differs")):
        for item in lines_of(answers, 1):
            if item["said_paying_years"]:
                item.update(check="payment_years", said_paying_years=years)
        assert by_promise(run(answers))[1]["verdict"] == verdict


def test_payment_years_filed_under_another_heading(answers):
    for item in lines_of(answers, 1):
        item["check"] = "other"
    answers["match:1:1"] = {"passages": [11], "comparison": "", "best": 11, "verdict": "differs"}
    answers["second_look:1:1"] = {"relation": "contradicts", "passage": 11}
    finding = by_promise(run(answers))[1]
    assert (finding["verdict"], finding["check"], finding["policy_years"]) == ("differs", "payment_years", 10)


def test_wrong_figure_is_not_used(answers):
    for reading in ("facts:1", "facts:2"):
        answers[reading]["guaranteed_maturity"]["value"] = 2_000_000
        answers[reading]["free_look_days"]["value"] = 15
        answers[reading]["frequency"]["value"] = "monthly"
    result = run(answers)
    assert result["returns"] is None and result["deadline"] is None


def test_figure_is_not_used_if_two_readings_disagree(answers):
    answers["facts:2"]["paying_years"] = {"passage": 10, "value": 20}
    assert run(answers)["returns"] is None


def test_empty_reading_of_the_figures_is_repeated(answers):
    answers["facts:3"] = answers["facts:4"] = answers["facts:1"]
    answers["facts:1"], answers["facts:2"] = None, {}
    assert run(answers)["deadline"]["days_left"] == 26


@pytest.mark.parametrize("early", ["yes", "unsure"])
def test_no_return_when_policy_may_pay_out_early(answers, early):
    answers["early_payout"] = {"pays_early": early}
    assert run(answers)["returns"] is None


def test_yearly_return():
    assert money.yearly_return(100_000, "yearly", 10, 20, 2_000_000) == pytest.approx(0.04519, abs=1e-5)
    assert money.yearly_return(100_000, "single", 1, 10, 200_000) == pytest.approx(2 ** 0.1 - 1)
    assert money.yearly_return(100_000, "yearly", 10, 20, 900_000) < 0
    monthly = money.yearly_return(1000, "monthly", 1, 1, 12_000 * 1.05)
    assert 0.09 < monthly < 0.10
    with pytest.raises(ValueError):
        money.yearly_return(100_000, "yearly", 25, 20, 1)


def test_cancel_by_counts_down_and_goes_negative():
    assert money.cancel_by(date(2026, 12, 1), 15, date(2026, 12, 16))["days_left"] == 0
    assert money.cancel_by(date(2026, 12, 1), 15, date(2026, 12, 17))["days_left"] == -1


def test_numbers_and_quotes():
    assert numbers("Rs. 1,00,000 for 10 years") == {100_000, 10}
    assert numbers("₹12 lakh, 1.5 crore, 5 లక్షల") == {1_200_000, 15_000_000, 500_000}
    assert numbers("30% of 2,00,000.") == {30, 200_000}


def test_wrong_amount_in_a_translation_is_not_shown():
    assert checks._same_figures("10,00,000 life cover ఉంటుంది", "There is a life cover of ten lakh, 10 lakh")
    assert not checks._same_figures("10,00,000 life cover ఉంటుంది", "There is a life cover of 10,000,000")
    assert checks._same_figures("పది లక్షల life cover", "Life cover of ten lakh")


def test_long_turn_gets_a_short_clip():
    line = {"id": "L1", "start": 10, "end": 30, "text": "a" * 49 + ". " + "b" * 49 + "."}
    clips = [(part["start"], part["end"]) for part, _ in checks._split_line(line)]
    assert clips == [(10, 20.0), (20.0, 30.0)]  # no overlap
    clips = [(part["start"], part["end"]) for part, _ in checks._split_line(line | {"pauses": [12.0, 18.6, 27.0]})]
    assert clips == [(10, 18.6), (18.6, 30.0)]  # the pause nearest to the likely place
    assert checks._split_line({**line, "start": None})[1][0]["start"] is None


def test_policy_is_split_into_passages():
    table = "<table><tr><td>Policy term</td><td>20 years</td></tr><tr><td>Mode</td><td>Yearly</td></tr></table>"
    assert passages(table) == ["Policy term 20 years", "Mode Yearly"]
    assert passages("Pay Rs. 500 a year. Then stop.") == ["Pay Rs. 500 a year. Then stop."]
    long = "The company shall pay the benefit of Rs. 5,000 on the due date. " * 20
    assert len(passages(long)) > 2 and " ".join(passages(long)) == long.strip()
    assert pieces("Money doubles, that is guaranteed. Yes. You can take a loan at any time you like.", 25, 300) == [
        "Money doubles, that is guaranteed. Yes.", "You can take a loan at any time you like."]


def test_letter_matches_its_evidence(answers):
    recorded = wording.letter(run(answers), date(2026, 12, 20), TODAY)
    assert "(recording, 0:08)" in recorded and "30-day free-look" in recorded and "life cover of ten lakh" not in recorded
    assert "I could not find this in the policy document" in recorded
    retold = wording.letter(run(answers, source="retelling"), None, TODAY)
    assert "As I recall" in retold and "recording" not in retold and "[date you received the policy]" in retold


def test_spoken_summary_makes_sense_without_the_screen(answers):
    result = run(answers)
    assert "one of them in the policy at all" in wording.summary(result)["en"]
    assert "this promise" not in wording.summary(result)["en"]
    result["findings"] = result["findings"][:1]
    assert wording.summary(result)["en"].startswith("1 promise does not match your policy. We could not find this promise")


def test_rupees():
    assert [wording.rupees(n) for n in (5, 1000, 100_000, 12_345_678)] == ["₹5", "₹1,000", "₹1,00,000", "₹1,23,45,678"]


def test_lost_pages_are_reported():
    results = [{"pages": [{"page_num": 2, "status": "completed", "blocks": [
        {"text": "b", "reading_order": 2, "bbox_norm": [0, 0, 1, 0.5]}, {"text": "a", "reading_order": 1}]}]}]
    assert sarvam_api.pages_from_results(results, 21, 3) == [
        {"page": 21, "ok": False, "blocks": []}, {"page": 22, "ok": True, "blocks": [{"text": "a", "box": None}, {"text": "b", "box": [0, 0, 1, 0.5]}]}, {"page": 23, "ok": False, "blocks": []}]


class Visit:
    client = None

    def __init__(self, address):
        self.headers = {"x-forwarded-for": address}


def test_daily_limits(monkeypatch):
    monkeypatch.setitem(main.LIMITS, "check", (2, 3))
    monkeypatch.setattr(main, "_used", {})
    main._spend("check", Visit("1.1.1.1"))
    main._spend("check", Visit("1.1.1.1"))
    with pytest.raises(main.HTTPException) as stopped:
        main._spend("check", Visit("1.1.1.1"))
    assert stopped.value.status_code == 429
    main._spend("check", Visit("2.2.2.2"))
    with pytest.raises(main.HTTPException):
        main._spend("check", Visit("3.3.3.3"))
    monkeypatch.setattr(main, "_used_day", date(2020, 1, 1))
    main._spend("check", Visit("1.1.1.1"))


def test_budget_in_rupees_stops_paid_calls(monkeypatch):
    monkeypatch.setenv("SVS_DAILY_RUPEES", "10")
    monkeypatch.setattr(main, "_used", {})
    budget = sarvam_api.Budget()
    monkeypatch.setattr(sarvam_api, "budget", budget)
    budget.pay(input=100_000, output=40_000, page=10)
    assert budget.spent == pytest.approx(7)
    budget.check(page=5)
    with pytest.raises(sarvam_api.SarvamError):
        budget.check(page=6)
    budget.pay(page=6)
    monkeypatch.setattr(sarvam_api, "_client", lambda: None)
    monkeypatch.delenv("SVS_CACHE_DIR", raising=False)
    with pytest.raises(sarvam_api.SarvamError):
        sarvam_api.ask("x", "s", "u", {})
    with pytest.raises(sarvam_api.SarvamError):
        sarvam_api.speak("x")
    with pytest.raises(main.HTTPException):
        main._spend("check", Visit("1.1.1.1"))
    budget.day = date(2020, 1, 1)
    budget.check()


def photo(size=(300, 400), sideways=False):
    from PIL import Image

    image, out = Image.new("RGB", size, "white"), io.BytesIO()
    exif = Image.Exif()
    if sideways:
        exif[0x0112] = 6
    image.save(out, "JPEG", exif=exif)
    return out.getvalue()


def test_photos_become_upright_pages_in_order():
    from pypdf import PdfReader

    pages = PdfReader(io.BytesIO(sarvam_api.pdf_from_photos([photo(), photo((400, 300)), photo((400, 300), sideways=True)]))).pages
    assert [p.mediabox.height > p.mediabox.width for p in pages] == [True, False, True]
    with pytest.raises(Exception):
        sarvam_api.pdf_from_photos([b"junk"])


def test_translations_are_shown_only_if_every_figure_and_a_second_reader_agree(answers):
    findings = run(answers)["findings"]
    clauses = {f["clause"]["quote"] for f in findings if f["clause"]}
    spoken = {f["promise"]["quote"] for f in findings}

    def found(language="hi", translation=lambda text: "अनुवाद " + text, faithful="yes", machine=lambda text, language: "बेकार"):
        def ask(name, system, user, schema, think=False):
            return {"faithful": faithful} if name.startswith("faithful") else {"translation": translation(user)}
        return checks.translations(ask, machine, findings, "te", language)

    assert set(found(translation=lambda text: "हिन्दी " * 40 + text)) == clauses | spoken
    assert set(found("te", lambda text: "తెలుగు " * 40 + text)) == clauses  # the call is in Telugu already
    assert not found(translation=lambda text: "हिन्दी " * 40 + text, faithful="no")
    assert not found(translation=lambda text: text)  # not translated at all
    lost = found(translation=lambda text: "हिन्दी " * 40 + "".join(x for x in text if not x.isdigit()))
    assert not [text for text in lost if numbers(text)]
    assert set(found(translation=lambda text: "", machine=lambda text, language: "हिन्दी " * 40 + text)) == clauses


def test_every_language_has_every_sentence():
    for language, said in words.WORDS.items():
        missing = set(words.WORDS["en"]) - set(said) - {"one_day", "one_unsure_more", "unsure_more"}
        assert not missing, language
        for key, text in said.items():
            assert set(re.findall(r"{(\w+)}", text)) == set(re.findall(r"{(\w+)}", words.WORDS["en"][key])), (language, key)
            assert written_in(text) == SCRIPTS.get(language)


def test_amounts_in_every_language():
    for text in ("5 लाख", "5 லட்சம்", "5 ಲಕ್ಷ", "5 లక్షలు", "5 lakh", "५,००,०००", "5 ലക്ഷം", "5 লাখ", "5 લાખ", "5 ਲੱਖ", "5 ଲକ୍ଷ"):
        assert numbers(text) == {500_000}, text
    for text in ("2 करोड़", "2 கோடி", "2 ಕೋಟಿ", "2 కోట్లు", "2 കോടി", "2 कोटी", "2 কোটি", "2 કરોડ", "2 ਕਰੋੜ", "2 କୋଟି"):
        assert numbers(text) == {20_000_000}, text
    assert written_in("Policy 5 lakh") is None and written_in("यह policy अच्छी है।") == "Devanagari"


def test_length_of_a_recording():
    assert sarvam_api.audio_seconds(samples.voice("te")) == pytest.approx(30, abs=1)
    with pytest.raises(Exception):
        sarvam_api.audio_seconds(b"junk")


def test_every_sample_clause_has_a_place_on_the_page(answers):
    boxes = [f["clause"]["box"] for f in run(answers)["findings"] if f["clause"]]
    assert len(boxes) == 4 and all(0 < b[0] < b[2] < 1 and 0 < b[1] < b[3] < 1 for b in boxes)


def test_split_pdf():
    pdf = (samples.FOLDER / "policy.pdf").read_bytes()
    assert [(first, count) for first, count, _ in sarvam_api.split_pdf(pdf, 4)] == [(1, 4), (5, 2)]


def test_speech_output():
    entry = {"transcript": " hi ", "start_time_seconds": 1, "end_time_seconds": 2, "speaker_id": "0"}
    assert sarvam_api.lines_from_output({"diarized_transcript": {"entries": [entry]}}) == [
        {"id": "L1", "speaker": "0", "start": 1, "end": 2, "text": "hi"}]
    assert sarvam_api.lines_from_output({"transcript": "x", "diarized_transcript": None})[0]["text"] == "x"


def finish(client, response):
    assert response.status_code == 200, response.text
    for _ in range(200):
        job = client.get(f"/api/jobs/{response.json()['job']}").json()
        if job["status"] != "running":
            return job
    raise AssertionError("job did not finish")


def test_web_sample_without_a_key(monkeypatch):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    client = TestClient(main.app)
    assert client.get("/api/sample/call/te").headers["content-type"] == "audio/mpeg"
    sample = client.get("/api/sample").json()
    job = finish(client, client.post("/api/check", json=sample | {"sample": True}))
    assert job["status"] == "done" and job["result"]["prepared"] is True
    assert "4 promises" in job["result"]["summary"]["en"]
    assert client.get(f"/api/jobs/{list(main._jobs)[-1]}/voice/te").content == samples.voice("te")
    assert client.get(f"/api/jobs/{list(main._jobs)[-1]}/voice/en").content == samples.voice("en")
    assert client.post("/api/check", json=sample).status_code == 503
    assert client.post("/api/read", files={"policy": b"x"}).status_code == 503


def test_unchanged_sample_is_free_even_with_a_key(monkeypatch, answers):
    asked = []
    monkeypatch.setenv("SARVAM_API_KEY", "not-a-key")
    monkeypatch.setattr(main, "_used", {})
    monkeypatch.setattr(sarvam_api, "ask", lambda name, *_, think=False: asked.append(name) or answers.get(name))
    client = TestClient(main.app)
    sample = client.get("/api/sample").json() | {"sample": True}
    assert finish(client, client.post("/api/check", json=sample))["result"]["prepared"] and not asked
    sample["lines"][2]["text"] += " Changed."
    assert not finish(client, client.post("/api/check", json=sample))["result"]["prepared"] and asked


def test_be_the_agent(monkeypatch, answers):
    asked = []
    monkeypatch.setattr(main, "_used", {})
    monkeypatch.setattr(sarvam_api, "ask", lambda name, *_, think=False: asked.append(name) or answers.get(name))
    monkeypatch.setattr(sarvam_api, "hear", lambda sound, suffix, language: "pay once")
    client = TestClient(main.app)
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    for language in LANGUAGE_NAMES:
        promises = client.get(f"/api/sample/promises/{language}").json()
        assert len(promises) == 5
        for promise in promises:
            job = finish(client, client.post("/api/try", data={"spoken": language, "promise": promise["id"]}))["result"]
            assert [f["promise"]["quote"] for f in job["findings"]] == [promise["quote"]] and job["prepared"]
    assert not asked and client.post("/api/try", data={"typed": "pay once"}).status_code == 503
    monkeypatch.setenv("SARVAM_API_KEY", "not-a-key")
    assert client.post("/api/try", data={"typed": " "}).status_code == 400
    answers["promises:1:1"]["lines"] = [x | {"line": 1} for x in lines_of(answers, 1) if x["kind"] == "claim"][:1]
    answers["promises:1:2"] = answers["promises:1:3"] = answers["promises:1:1"]
    done = finish(client, client.post("/api/try", data={"typed": "pay once", "spoken": "en"}))["result"]
    assert done["findings"][0]["policy_years"] == 10 and not [x for x in asked if x.startswith("facts")]
    monkeypatch.setattr(sarvam_api, "audio_seconds", lambda sound: 5)
    spoken = finish(client, client.post("/api/try", files={"audio": ("a.webm", b"x")}))["result"]
    assert spoken["heard"] == "pay once"
    monkeypatch.setattr(sarvam_api, "audio_seconds", lambda sound: 40)
    assert client.post("/api/try", files={"audio": ("a.webm", b"x")}).status_code == 400


def test_english_call(monkeypatch, answers):
    monkeypatch.setenv("SARVAM_API_KEY", "not-a-key")
    monkeypatch.setattr(main, "_used", {})
    monkeypatch.setattr(sarvam_api, "ask", replies(answers))
    client = TestClient(main.app)
    body = {"lines": samples.conversation(), "pages": samples.pages(), "source": "recording", "spoken": "en", "sample": True}
    done = finish(client, client.post("/api/check", json=body))["result"]
    assert done["prepared"] is False and done["spoken"] == "en" and {f["by"] for f in done["findings"]} <= {"years", "readers"}


def test_evidence_file(monkeypatch):
    from pypdf import PdfReader

    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    client = TestClient(main.app)
    for language in ("te", "ta", "or"):
        sample = client.get(f"/api/sample?language={language}").json()
        started = client.post("/api/check", json=sample | {"sample": True})
        job = started.json()["job"]
        result = finish(client, started)["result"]
        made = client.post(f"/api/jobs/{job}/evidence", data={"letter": "Dear Sir [name]"})
        pages = [page.extract_text() for page in PdfReader(io.BytesIO(made.content)).pages]
        assert re.search(r"at 0:0\d in the recording", pages[0]) and "Dear Sir [name]" in "".join(pages)
        marked = {f["clause"]["page"] for f in result["findings"] if f["verdict"] == "differs"}
        assert len([p for p in pages if "SAMPLE DOCUMENT" in p]) == len(marked)
    main._jobs[job]["result"]["prepared"] = False
    assert client.post(f"/api/jobs/{job}/evidence", data={"letter": ""}).status_code == 400
    assert client.post(f"/api/jobs/{job}/evidence", files=[("policy", ("1.jpg", photo()))]).status_code == 200


def test_a_heading_is_never_the_evidence():
    pages = [{"page": 1, "ok": True, "blocks": [{"text": x, "box": None} for x in ("Participation in profits", "The bonus is not guaranteed.")]}]
    clauses = checks._clauses(pages)
    assert checks._under(clauses, 1) == 2 and checks._under(clauses, 2) == 2


def test_web_upload_flow_with_sarvam_replaced(monkeypatch, answers):
    monkeypatch.setenv("SARVAM_API_KEY", "not-a-key")
    monkeypatch.setattr(main, "_used", {})
    monkeypatch.setattr(sarvam_api, "transcribe", lambda sound, suffix, speakers, spoken: samples.conversation())
    monkeypatch.setattr(sarvam_api, "read_policy", lambda pdf, report: report(2) or samples.pages())
    monkeypatch.setattr(sarvam_api, "ask", replies(answers))
    client = TestClient(main.app)
    pdf = (samples.FOLDER / "policy.pdf").read_bytes()
    read = finish(client, client.post("/api/read", files={"policy": ("p.pdf", pdf), "audio": ("a.mp3", samples.voice("te"))}))
    assert read["progress"]["call"] == [1, 1] and read["progress"]["pages"][0] == 2
    read = read["result"]
    done = finish(client, client.post("/api/check", json=read | {"received": None}))
    assert done["progress"]["promises"] == [5, 5]
    done = done["result"]
    assert done["prepared"] is False and "days_left" not in done["deadline"]
    photos = [("policy", ("1.jpg", photo())), ("policy", ("2.jpg", photo()))]
    assert finish(client, client.post("/api/read", files=photos, data={"typed": "x"}))["status"] == "done"
    assert client.post("/api/read", files=[*photos, ("policy", ("p.pdf", pdf))], data={"typed": "x"}).status_code == 400
    assert client.post("/api/read", files={"policy": ("p.pdf", pdf), "audio": ("a.mp3", b"junk")}).status_code == 400
    monkeypatch.setattr(sarvam_api, "audio_seconds", lambda sound: 1201)
    assert client.post("/api/read", files={"policy": ("p.pdf", pdf), "audio": ("a.mp3", samples.voice("te"))}).status_code == 400
    assert client.post("/api/read", files={"policy": ("p.pdf", b"junk")}, data={"typed": "x"}).status_code == 400
    assert client.post("/api/read", files={"policy": ("p.pdf", pdf)}).status_code == 400
    assert client.post("/api/check", json=read | {"received": "2999-01-01"}).status_code == 400


def test_a_slow_translation_does_not_hold_up_the_others(monkeypatch, answers):
    import threading

    hold, calls = threading.Event(), []

    def ask(name, system, user, schema, think=False):
        calls.append(name)
        if name.startswith("faithful"):
            if name.endswith(":1"):
                hold.wait(10)
            return {"faithful": "yes"}
        return {"translation": "हिन्दी " * 40 + user}

    monkeypatch.setenv("SARVAM_API_KEY", "not-a-key")
    monkeypatch.setattr(sarvam_api, "ask", replies(answers))
    client = TestClient(main.app)
    sample = client.get("/api/sample").json()
    sample["lines"][2]["text"] += " Changed."
    monkeypatch.setattr(main, "_used", {})
    job = client.post("/api/check", json=sample).json()["job"]
    wait_until(lambda: client.get(f"/api/jobs/{job}").json()["status"] == "done")
    monkeypatch.setattr(sarvam_api, "ask", ask)
    get = lambda: client.get(f"/api/jobs/{job}/translations/hi").json()  # noqa: E731
    wait_until(lambda: get()["texts"])
    early = get()
    assert not early["done"]
    hold.set()
    wait_until(lambda: get()["done"])
    assert len(get()["texts"]) > len(early["texts"]) and len(calls) == len(set(calls))  # asked many times, paid once

    def broken(*_, **__):
        raise sarvam_api.SarvamError("busy")

    monkeypatch.setattr(sarvam_api, "ask", broken)
    get = lambda: client.get(f"/api/jobs/{job}/translations/ta").json()  # noqa: E731
    wait_until(lambda: get()["done"])
    monkeypatch.setattr(sarvam_api, "ask", lambda name, *_, **__: {"translation": "தமிழ் " * 40 + _[1], "faithful": "yes"})
    wait_until(lambda: get()["texts"])  # a failure is not kept


def wait_until(ready):
    for _ in range(200):
        if ready():
            return
        time.sleep(0.02)
    raise AssertionError("still waiting")


def test_a_maturity_clause_cannot_break_a_promise_about_taking_money_out():
    maturity = "Maturity benefit: If the policy has not lapsed or been surrendered, we pay Rs. 5,00,000 at the end of the term."
    leaving = "On surrender after two years we pay 30% of the premiums."
    general = "Nothing is payable to a living policyholder before the end of the policy term."

    def verdict(*texts, cited, alone="contradicts"):
        pages = [{"page": 1, "ok": True, "blocks": [{"text": t, "box": None} for t in texts]}]

        def ask(name, system, user, schema, think=False):
            if name.startswith("promises"):
                return {"lines": [{"line": 1, "english": "Withdraw all your money at any time.", "who": "seller", "kind": "claim", "firm": "yes",
                                   "said_paying_years": None, "check": "lock_in"}]}
            if name.startswith("match"):
                return {"passages": list(range(1, len(texts) + 1)), "comparison": "", "best": cited, "verdict": "differs"}
            if name.endswith("alone"):
                return {"relation": alone, "passage": None}
            return {"relation": "contradicts", "passage": cited} if name.startswith("second_look") else {}

        line = {"id": "L1", "speaker": "", "start": None, "end": None, "text": "Withdraw all your money at any time."}
        finding, = checks.run(ask, [line], pages, "retelling", None, date.today(), "en")["findings"]
        return finding["verdict"], finding["clause"] and finding["clause"]["quote"]

    assert verdict(maturity, cited=1) == ("not_sure", None)  # and it is not shown as if it were about this promise
    assert verdict(maturity, leaving, cited=1) == ("differs", leaving)
    assert verdict(maturity, leaving, cited=1, alone="neither") == ("not_sure", None)
    assert verdict(general, leaving, cited=1) == ("differs", leaving)  # the clause with a figure says more
    assert verdict(general, leaving, cited=1, alone="neither") == ("differs", general)
    assert not checks._on_leaving("If the life assured dies before the end of the policy term, we pay the sum assured.")


def test_unread_pages_are_never_an_all_clear():
    result = samples.result("te")
    good = [f for f in result["findings"] if f["verdict"] == "agrees"]
    whole = wording.summary(result | {"findings": good})["en"]
    partly = wording.summary(result | {"findings": good, "pages_read": 5})["en"]
    assert "matches your policy" in whole
    assert partly.startswith("We could not read every page") and "matches your policy" not in partly


def test_evidence_shows_everything_and_labels_the_demonstration():
    from pypdf import PdfReader

    policy = (samples.FOLDER / "policy.pdf").read_bytes()
    for prepared in (True, False):
        result = main._dress(samples.result("te"), "te", prepared, date(2026, 12, 20))
        assert ("DEMONSTRATION ONLY" in result["letter"]) is prepared
        text = [page.extract_text() for page in PdfReader(io.BytesIO(evidence.make(result, policy, result["letter"], date.today()))).pages]
        assert "Promises that match" in "".join(text) and "4.5% a year" in "".join(text) and "1.2% a year" in "".join(text)
        ours = [page for page in text if "Made with Said vs Signed" in page]
        assert len(ours) == 3 and all(("DEMONSTRATION ONLY" in page) is prepared for page in ours)


def test_sarvam_calls_match_the_sdk(monkeypatch):
    """Runs the real SDK against replies shaped like Sarvam's documentation."""
    import base64

    import httpx
    from sarvamai import SarvamAI

    seen = []

    def reply(request):
        path = request.url.path
        seen.append((path, request.headers.get("api-subscription-key"), request.content))
        if path.endswith("chat/completions"):
            message = {"role": "assistant", "content": '```json\n{"matches": []}\n```'}
            return httpx.Response(200, json={"id": "1", "object": "chat.completion", "created": 1, "model": "sarvam-105b",
                                             "choices": [{"index": 0, "finish_reason": "stop", "message": message}]})
        if path.endswith("systemone"):
            def pick(choice, options):
                rest = (1 - sure) / (len(options) - 1)
                return {"type": "choice", "choice": choice, "confidence": sure, "probabilities": {o: sure if o == choice else rest for o in options}}
            answers = {"relation": pick("contradicts", ["contradicts", "supports", "neither"]), "passage": pick("7", ["4", "7"])}
            return httpx.Response(status, json={"model": "sarvam-prism", "answers": answers, "usage": {"input_tokens": 9, "output_tokens": 0}})
        if path.endswith("speech-to-text"):
            return httpx.Response(200, json={"request_id": "1", "transcript": "pay once", "language_code": "en-IN"})
        if "text-to-speech" in path:
            return httpx.Response(200, json={"request_id": "1", "audios": [base64.b64encode(b"mp3").decode()]})
        usage = {"pages_total": 1, "pages_processed": 1, "pages_succeeded": 1, "pages_failed": 0}
        job = {"job_id": "j", "status": "completed", "created_at": "x", "updated_at": "x", "usage": usage, "run_id": "r"}
        if request.method == "GET" and "result" in path:
            block = {"block_id": "b", "text": "Hello", "layout_tag": "paragraph", "reading_order": 1,
                     "coordinates": {"x1": 1, "y1": 1, "x2": 2, "y2": 2}, "bbox_norm": [0, 0, 1, 1]}
            page = {"page_num": 1, "status": "completed", "image_width": 9, "image_height": 9, "blocks": [block]}
            document = {"filename": "p.pdf", "page_count": 6, "language": "en-IN", "status": "completed", "partial": False,
                        "warnings": [], "pages": [page]}
            return httpx.Response(200, json=job | {"type": "digitise", "documents": [document]})
        return httpx.Response(200, json=job)

    client = SarvamAI(api_subscription_key="k", httpx_client=httpx.Client(transport=httpx.MockTransport(reply)))
    monkeypatch.setattr(sarvam_api, "_client", lambda: client)
    monkeypatch.delenv("SVS_CACHE_DIR", raising=False)
    assert sarvam_api.ask("matches", "s", "u", {"type": "object"}) == {"matches": []}
    assert b'"json_schema"' in seen[-1][2] and seen[-1][1] == "k"
    # The second look goes to Prism. If Prism is unsure or fails, Sarvam 105B answers.
    pair, sure, status = "Promise:\nx\n\nPassages:\n[4] a\n[7] b", 0.9, 200
    assert sarvam_api.ask("second_look:1:1", "s", pair, {}, think=True) == {"relation": "contradicts", "passage": 7}
    for sure, status in ((0.3, 200), (0.9, 503)):
        assert sarvam_api.ask("second_look:1:1", "s", pair, {}, think=True) == {"matches": []}
    assert sarvam_api.speak("నమస్తే") == b"mp3"
    monkeypatch.setattr(sarvam_api, "audio_seconds", lambda sound: 5)
    assert sarvam_api.hear(b"x", ".webm", None) == "pay once" and b"unknown" in seen[-1][2]
    pages = sarvam_api.read_policy((samples.FOLDER / "policy.pdf").read_bytes())
    assert pages[0] == {"page": 1, "ok": True, "blocks": [{"text": "Hello", "box": [0, 0, 1, 1]}]}
    assert len(pages) == 6 and not pages[5]["ok"]


def test_every_error_is_translated():
    root = main.STATIC.parent
    server = "".join((root / "app" / f"{name}.py").read_text("utf-8") for name in ("main", "checks", "sarvam_api"))
    messages = re.findall(r'(?:SarvamError|CannotCheck)\("([^"]+)"', server) + re.findall(r'HTTPException\(\d+, "([^"]+)"', server)
    messages += re.findall(r'"error": "([^"]+)"', server)
    assert len(messages) >= 17
    for language in LANGUAGE_NAMES:
        translated = (main.STATIC / "lang" / f"{language}.js").read_text("utf-8")
        assert not [m for m in messages if f'"{m}": "' not in translated], language


def test_letter_and_pages_in_the_buyers_language():
    from pypdf import PdfReader

    result = main._dress(samples.result("hi"), "hi", False, date(2026, 12, 20))
    own = letters.letters(result, date(2026, 12, 20), date(2026, 12, 29))
    problems = [f for f in result["findings"] if f["verdict"] in ("differs", "missing")]
    assert set(own) == set(words.WORDS) - {"en"}
    for language, text in own.items():
        assert "20-12-2026" in text and "29-12-2026" in text
        for finding in problems:
            assert finding["promise"]["quote"] in text and (not finding["clause"] or finding["clause"]["quote"] in text)
    policy = (samples.FOLDER / "policy.pdf").read_bytes()
    pages = {code: len(PdfReader(io.BytesIO(evidence.make(result, policy, "Dear Sir", date.today(), language=code))).pages) for code in ("en", "hi", "ta", "or")}
    assert min(pages["hi"], pages["ta"], pages["or"]) > pages["en"]


def test_clips_are_cut_at_pauses():
    text = "You pay only once and that is all of it. Your money will double, and it is guaranteed. There is a life cover of ten lakh rupees too."
    line = {"text": text, "start": 0.0, "end": 9.0, "speaker": "0", "pauses": [3.1, 6.0]}  # by length alone the cut would be at 5.8
    parts = checks._split_line(line)
    assert [(p["start"], p["end"]) for p, _ in parts] == [(0.0, 6.0), (6.0, 9.0)]
    found = sarvam_api.pauses((samples.FOLDER / "en" / "call.mp3").read_bytes())
    assert len(found) > 5 and found == sorted(found)
    assert sarvam_api.with_pauses([line], b"not a sound") == [line]


def test_support_address(monkeypatch):
    client = TestClient(main.app)
    monkeypatch.delenv("SVS_SUPPORT", raising=False)
    assert client.get("/api/status").json()["support"] == ""
    monkeypatch.setenv("SVS_SUPPORT", "help@example.com")
    assert client.get("/api/status").json()["support"] == "help@example.com"


def test_a_page_header_is_never_the_evidence():
    header = "SAMPLE DOCUMENT. This is not a real policy."
    pages = [{"page": n, "ok": True, "blocks": [{"text": x, "box": None} for x in (header, rule)]} for n, rule in enumerate(
        ("The policy term is 20 years.", "Bonuses are paid at maturity.", "If you surrender the policy after two years, you get 30% of the premiums paid."), 1)]
    promise = {"id": 1, "quote": "Take it out any time", "english": "You can take out all the money any time.", "check": "lock_in", "firm": "yes", "said_paying_years": None}

    def judged(bests):
        def ask(name, *_, **__):
            if name.startswith("match"):
                return {"verdict": "differs", "best": bests[int(name[-1]) - 1], "passages": []}
            return {"relation": "contradicts", "passage": 6} if name.startswith("second_look") else {"found": "no", "passage": 0}
        return checks._judge(ask, [promise], checks._clauses(pages), {}, "", True, lambda **_: None)[0]

    assert (found := judged([1, 1, 6]))["verdict"] == "differs" and "surrender" in found["clause"]["quote"]
    assert (found := judged([1, 1, 1]))["verdict"] == "not_sure" and found["clause"] is None


def test_pay_once_is_shown_with_the_clause_that_has_the_years():
    texts = ("Premium instalment (without tax) Rs. 1,00,000", "The premium of Rs. 1,00,000 is payable yearly, for the full premium payment term of 10 years.", "The policy term is 20 years.")
    pages = [{"page": 1, "ok": True, "blocks": [{"text": x, "box": None} for x in texts]}]
    promise = {"id": 1, "quote": "Pay once", "english": "Pay 1,00,000 once.", "check": "payment_years", "firm": "yes", "said_paying_years": None}

    def ask(name, *_, **__):
        return {"verdict": "differs", "best": 1, "passages": [1]} if name.startswith("match") else {"relation": "contradicts", "passage": 1}
    found, = checks._judge(ask, [promise], checks._clauses(pages), {}, "", True, lambda **_: None)
    assert found["verdict"] == "differs" and "10 years" in found["clause"]["quote"]


def test_a_clause_beside_a_doubt_is_tied_to_the_promise():
    pages = [{"page": 1, "ok": True, "blocks": [{"text": x, "box": None} for x in ("The policy term is 20 years.", "Nomination: You may name a person.")]}]
    promise = {"id": 1, "quote": "Free car", "english": "You get a free car.", "check": "other", "firm": "yes", "said_paying_years": None}

    def judged(relation):
        def ask(name, *_, **__):
            return {"verdict": "differs", "best": 1, "passages": [1]} if name.startswith("match") else {"relation": relation, "passage": 1 if relation != "neither" else None}
        return checks._judge(ask, [promise], checks._clauses(pages), {}, "", True, lambda **_: None)[0]
    assert (found := judged("neither"))["verdict"] == "not_sure" and found["clause"] is None
    assert (found := judged("supports"))["verdict"] == "not_sure" and "20 years" in found["clause"]["quote"]


def test_pay_once_filed_under_another_heading_still_gets_the_clause_with_the_years():
    texts = ("Premium instalment (without tax) Rs. 1,00,000", "The premium of Rs. 1,00,000 is payable yearly, for the full premium payment term of 10 years.")
    pages = [{"page": 1, "ok": True, "blocks": [{"text": x, "box": None} for x in texts]}]

    def ask(name, *_, **__):
        return {"verdict": "differs", "best": 1, "passages": [1]} if name.startswith("match") else {"relation": "contradicts", "passage": 1}
    for english in ("Just pay Rs. 1,00,000 once. It is like a bank FD.", "1,00,000 once is enough, you need not pay again."):
        promise = {"id": 1, "quote": "x", "english": english, "check": "other", "firm": "yes", "said_paying_years": None}
        found, = checks._judge(ask, [promise], checks._clauses(pages), {}, "", True, lambda **_: None)
        assert "10 years" in found["clause"]["quote"]


def test_a_greeting_is_not_shown_as_a_doubtful_promise():
    pages = [{"page": 1, "ok": True, "blocks": [{"text": "The policy term is 20 years.", "box": None}]}]
    promise = {"id": 1, "quote": "Hello", "english": "Hello, I have a good plan for you.", "check": "other", "firm": "no", "said_paying_years": None}

    def judged(answer):
        def ask(name, *_, **__):
            if name.startswith("is_promise"):
                return answer
            return {"verdict": "differs", "best": 1, "passages": [1]} if name.startswith("match") else {"relation": "contradicts", "passage": 1}
        return [f["verdict"] for f in checks._judge(ask, [promise], checks._clauses(pages), {}, "", True, lambda **_: None)]
    assert judged({"promise": "no"}) == []
    assert judged({"promise": "yes"}) == judged(None) == ["not_sure"]


def test_one_reading_is_outvoted_by_three(answers):
    answers["facts:3"] = answers["facts:4"] = answers["facts:1"]
    answers["facts:2"]["paying_years"] = {"passage": 10, "value": 20}
    assert run(answers)["returns"]["guaranteed"]["yearly_return"] == 1.2
    answers["facts:4"] = answers["facts:2"]  # two against two settles nothing
    result = run(answers)
    assert result["returns"] is None and result["returns_missing"] == ["paying_years"]


def test_a_missing_return_is_explained(answers):
    assert run(answers)["returns_missing"] == []
    for given in ("no", "unsure", "yes"):
        answers["early_payout"] = {"pays_early": "unsure"}
        answers["early_payout:2"], answers["early_payout:3"] = {"pays_early": "no"}, {"pays_early": given}
        if given == "yes":
            answers["early_payout"] = {"pays_early": "yes"}
        result = run(answers)
        if given == "no":
            assert result["returns"] and result["returns_missing"] == []
        else:
            assert result["returns"] is None and result["returns_missing"] == ["early"]
    answers["early_payout"] = {"pays_early": "no"}
    for reading in ("facts:1", "facts:2"):
        for name in ("frequency", "guaranteed_maturity", "projected_maturity"):
            answers[reading][name] = {"passage": None, "value": None}
    assert run(answers)["returns_missing"] == ["frequency", "maturity"]


@pytest.mark.parametrize(("text", "yes"), [("Rs. 5,000 per annum", True), ("Rs. 5,000 p.a.", True), ("each policy year", True), ("every half year", False), ("half-yearly", False)])
def test_ways_to_say_yearly(text, yes):
    raw = {"frequency": {"passage": 1, "value": "yearly"}}
    assert bool(checks.verified_facts(raw, {1: {"quote": text, "page": 1}})) is yes


def test_a_single_premium_needs_no_payment_term():
    def fact(value):
        return {"value": value, "page": 1}
    facts = {"frequency": fact("single"), "instalment": fact(100_000), "term_years": fact(10), "guaranteed_maturity": fact(200_000)}
    assert checks.missing_figures(facts, False) == []
    assert checks.returns(facts, False)["guaranteed"]["yearly_return"] == 7.2
