import copy
import re
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import checks, main, money, samples, sarvam_api, wording
from app.text import contains, numbers

TODAY = date(2026, 12, 24)


@pytest.fixture
def answers():
    return copy.deepcopy({n: samples.ask(n, "", "", {}) for n in ("facts", "promises", "matches", "recheck", "second_look")})


def run(answers, pages=None, **options):
    args = {"source": "recording", "received": date(2026, 12, 20), "today": TODAY} | options
    return checks.run(lambda name, *_: answers[name], samples.conversation(), pages or samples.pages(), **args)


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


def test_invented_promise_is_dropped(answers):
    answers["promises"]["promises"][0]["quote"] = "ఈ మాట ఎవరూ చెప్పలేదు"
    assert len(run(answers)["findings"]) == 4


@pytest.mark.parametrize("change", [{"quote": "Surrender always returns nothing at all."}, {"page": 1}, {"page": 99}, {"quote": "the"}])
def test_clause_that_does_not_exist_is_never_an_accusation(answers, change):
    answers["matches"]["matches"][2].update(change)
    finding = by_promise(run(answers))[3]
    assert (finding["verdict"], finding["clause"]) == ("not_sure", None)


def test_unread_page_means_a_promise_cannot_be_called_missing(answers):
    pages = samples.pages()
    pages[5] = {"page": 6, "ok": False, "blocks": []}
    result = run(answers, pages)
    assert by_promise(result)[4]["verdict"] == "not_sure"
    assert (result["pages_read"], result["pages_total"]) == (5, 6)


def test_second_search_can_overturn_missing(answers):
    answers["recheck"]["matches"][0] = {"promise": 4, "verdict": "unclear", "page": 6, "quote": "This document is the entire contract."}
    finding = by_promise(run(answers))[4]
    assert finding["verdict"] == "not_sure" and finding["clause"]["page"] == 6


@pytest.mark.parametrize("reply", [[], [{"promise": 2, "contradicts": "unsure"}]])
def test_doubtful_second_look_removes_the_accusation(answers, reply):
    answers["second_look"]["answers"] = reply
    assert by_promise(run(answers))[2]["verdict"] == "not_sure"


def test_code_overrules_the_model_on_payment_years(answers):
    answers["matches"]["matches"][0]["verdict"] = "agrees"
    assert by_promise(run(answers))[1]["verdict"] == "differs"
    answers["promises"]["promises"][0]["said_paying_years"] = 10
    assert by_promise(run(answers))[1]["verdict"] == "agrees"


def test_wrong_figure_is_not_used(answers):
    answers["facts"]["guaranteed_maturity"]["value"] = 2_000_000
    answers["facts"]["free_look_days"]["value"] = 15
    result = run(answers)
    assert "guaranteed" not in result["returns"] and result["deadline"] is None


@pytest.mark.parametrize("early", [True, None])
def test_no_return_when_policy_may_pay_out_early(answers, early):
    answers["facts"]["pays_out_before_maturity"] = early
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
    assert contains("<td>Policy</td><td>term  20 years</td>", "Policy term 20 years")
    assert contains("bank ఎఫ్\u200cడీ లాంటిదే", "ఎఫ్డీ లాంటిదే")


def test_letter_matches_its_evidence(answers):
    recorded = wording.letter(run(answers), date(2026, 12, 20), TODAY)
    assert "(recording, 0:10)" in recorded and "30-day free-look" in recorded and "life cover of ten lakh" not in recorded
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


def test_daily_limit(monkeypatch):
    monkeypatch.setenv("SVS_DAILY_LIMIT", "1")
    monkeypatch.setattr(main, "_spent", {})
    main._spend("check")
    with pytest.raises(main.HTTPException) as stopped:
        main._spend("check")
    assert stopped.value.status_code == 429
    main._spent["check"] = (date(2020, 1, 1), 1)
    main._spend("check")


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
    sample = client.get("/api/sample").json()
    job = finish(client, client.post("/api/check", json=sample | {"sample": True}))
    assert job["status"] == "done" and job["result"]["prepared"] is True
    assert "4 promises" in job["result"]["summary"]["en"]
    assert client.post("/api/check", json=sample).status_code == 503
    assert client.post("/api/read", files={"policy": b"x"}).status_code == 503


def test_web_upload_flow_with_sarvam_replaced(monkeypatch, answers):
    monkeypatch.setenv("SARVAM_API_KEY", "not-a-key")
    monkeypatch.setattr(sarvam_api, "transcribe", lambda sound, suffix, speakers: samples.conversation())
    monkeypatch.setattr(sarvam_api, "read_policy", lambda pdf: samples.pages())
    monkeypatch.setattr(sarvam_api, "ask", lambda name, *_: answers[name])
    client = TestClient(main.app)
    pdf = (samples.FOLDER / "policy.pdf").read_bytes()
    read = finish(client, client.post("/api/read", files={"policy": ("p.pdf", pdf), "audio": ("a.mp3", b"x")}))["result"]
    done = finish(client, client.post("/api/check", json=read | {"received": None}))["result"]
    assert done["prepared"] is False and "days_left" not in done["deadline"]
    assert client.post("/api/read", files={"policy": ("p.pdf", b"junk")}, data={"typed": "x"}).status_code == 400
    assert client.post("/api/read", files={"policy": ("p.pdf", pdf)}).status_code == 400
    assert client.post("/api/check", json=read | {"received": "2999-01-01"}).status_code == 400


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
    assert sarvam_api.speak("నమస్తే") == b"mp3"
    pages = sarvam_api.read_policy((samples.FOLDER / "policy.pdf").read_bytes())
    assert pages[0] == {"page": 1, "ok": True, "blocks": [{"text": "Hello", "box": [0, 0, 1, 1]}]}
    assert len(pages) == 6 and not pages[5]["ok"]


def test_every_error_has_telugu():
    root = main.STATIC.parent
    server = "".join((root / "app" / f"{name}.py").read_text("utf-8") for name in ("main", "checks", "sarvam_api"))
    messages = re.findall(r'(?:SarvamError|CannotCheck)\("([^"]+)"', server) + re.findall(r'HTTPException\(\d+, "([^"]+)"', server)
    messages += re.findall(r'"error": "([^"]+)"', server)
    translated = (main.STATIC / "app.js").read_text("utf-8")
    assert len(messages) >= 18 and not [m for m in messages if f'"{m}": "' not in translated]
