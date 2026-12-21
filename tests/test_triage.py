import json

import pytest
from streamlit.testing.v1 import AppTest

from triage import ROOT, PRIVATE, load, process, serialize


def index(data):
    return {r["email_id"]: r for r in process(data)["results"]}


def test_baseline():
    rows = index(load())
    assert len(rows) == 24
    for decision, ids in {
        "suggested_reply": "04 05 09 10 17 19 22 24",
        "human_review": "02 03 08 11 13 14 15 18 20 21 23",
        "non_support": "06 16",
        "consolidated": "01 07 12"
    }.items():
        assert {k for k, r in rows.items() if r["decision"] == decision} == {
            "m" + i for i in ids.split()}
    assert all(bool(r["suggested_reply"]) == (r["decision"] == "suggested_reply")
               and r["requires_approval"] for r in rows.values())
    assert rows["m11"]["priority"] == "urgent"
    assert all(rows[k]["priority"] == "high" for k in ("m03", "m08", "m15", "m20"))
    assert rows["m14"]["ticket_id"] is None
    assert not rows["m21"]["ticket_found"]
    assert rows["m01"]["superseded_by"] == rows["m07"]["superseded_by"] == "m15"
    assert rows["m12"]["superseded_by"] == "m22"


def test_facts():
    rows = index(load())
    assert "12 December 2026" in rows["m05"]["suggested_reply"]
    assert "02:00 PM - 05:00 PM" in rows["m05"]["suggested_reply"]
    assert "SR-40133" in rows["m24"]["suggested_reply"]
    for key in ("m04", "m24"):
        assert rows[key]["suggested_reply"].startswith("Namaste")
    assert "assign nahi" in rows["m04"]["suggested_reply"]
    assert "No visit date" in rows["m10"]["suggested_reply"]


def test_export():
    data = load()
    output = serialize(process(data))
    assert json.loads(output) == process(data)
    for m in data["inbox"]:
        assert m["body"] not in output
        for private in PRIVATE.findall(m["body"]):
            assert private not in output
    assert "sensitive_identifier" in index(data)["m08"]["risk_flags"]


@pytest.mark.parametrize("slot", [None, "", "bad", "17:00-14:00"])
def test_invalid_slot(slot):
    data = load()
    data["open_tickets_export"]["tickets"][0]["slot"] = slot
    assert not index(data)["m05"]["suggested_reply"]


@pytest.mark.parametrize("body", ["Hello", "Status SR-40087 and SR-40118",
                                  "Burning smell, status SR-40087",
                                  "Cancel SR-40087", "Status SR-40087 call 9000012345"])
def test_abstain(body):
    data = load()
    data["inbox"] = [dict(data["inbox"][4], subject="", body=body)]
    assert index(data)["m05"]["decision"] == "human_review"


def test_time():
    data = load()
    assert not any(r["suggested_reply"] for r in process(data, data["client_brief"]["received"])["results"])
    data["open_tickets_export"]["tickets"][0]["visit_date"] = "2026-12-11"
    assert not index(data)["m05"]["suggested_reply"]


def test_dashboard():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception
    assert [m.value for m in app.metric] == ["24", "11", "8", "3", "2"]
    assert app.radio[0].value == "m11"
    assert app.get("download_button")
    app.radio[0].set_value("m08").run()
    assert any("[redacted]" in t.value for t in app.text)
    app.selectbox[0].select("Drafts").run()
    assert not app.exception
    assert len(app.radio[0].options) == 8
    app.radio[0].set_value("m24").run()
    assert any("Namaste" in t.value for t in app.text)


def test_prior_safety_report_blocks_later_status_draft():
    data = load()
    mail = data["inbox"][4]
    data["inbox"].append(dict(mail, id="earlier", received=data["inbox"][0]["received"],
                              body="Smoke coming from SR-40087"))
    rows = index(data)
    assert rows["earlier"]["priority"] == "urgent"
    assert rows["earlier"]["superseded_by"] is None
    assert rows["m05"]["reason_codes"] == ["prior_unresolved_issue"]
    assert rows["m05"]["suggested_reply"] is None


def test_review_override_drops_draft():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.radio[0].set_value("m05").run()
    app.radio[1].set_value("Route to agent")
    app.text_input[0].set_value("Check 9000012345")
    app.button[0].click().run()
    assert app.session_state["reviews"]["m05"] == {
        "outcome": "Route to agent", "note": "Check [redacted]"}
