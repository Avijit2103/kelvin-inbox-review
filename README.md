# Kelvin Support Triage

Kelvin's three agents handle about 1,800 emails a week. This local pilot prepares routine service replies and puts urgent cases first. It uses the supplied fictional inbox. It never sends mail, updates tickets or contacts a model. Every draft requires an agent to verify identity and current service details.

[Watch the 27-second walkthrough](https://raw.githubusercontent.com/Avijit2103/kelvin-inbox-review/main/walkthrough.mp4) · Captioned MP4, 1.4 MB

See the urgent safety report, check a draft against its ticket and route it to an agent for confirmation.

[Client note](CLIENT_NOTE.md) · [All 24 decisions and drafts](output/results.json) · [Original sample](https://hiring.id8devhub.com/datasets/client-inbox.json)

Run the full batch from the project root with Python 3.11+ and no dependencies.

```sh
python triage.py
```

This regenerates output/results.json. Use python3 if that is your interpreter name. The dashboard is optional.
## Interactive review

Use Python 3.11 or 3.12. From the project root in PowerShell, run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open http://127.0.0.1:8501 and use Ctrl+C to stop the server. On macOS or Linux use python3 to create the environment and .venv/bin/python for subsequent commands. No API key is needed.

To verify and regenerate the report, run

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe triage.py
```

## Two-minute demo

1. Start with m11. A burning smell gets urgent review without troubleshooting advice. Select m08 to see identifier masking.
2. Open m15. The first two messages are linked so the agent can investigate one complaint. Select m14 to see why a partial reference is insufficient.
3. Choose Drafts and open m05 for the recorded appointment, m10 for a pending part, and m24 for a Hinglish answer from a normalized reference.
4. Download all decisions. Filtering changes the view only. The CLI writes the same report to [output/results.json](output/results.json).

| Decision | Count | Agent action |
| --- | ---: | --- |
| Human review | 11 | Resolve safety, privacy, billing, complaint, action or data gaps |
| Suggested reply | 8 | Check ownership and fresh ticket data, then edit as needed |
| Consolidated | 3 | Follow the superseded_by link to the latest message ID |
| Non-support | 2 | Route vendor and sales correspondence separately |

These are replay results for 24 emails and 13 tickets. They do not measure live accuracy or time saved.

## How decisions work

- [triage.py](triage.py) reads [the fixture](data/client-inbox.json), sorts by timestamp and checks sensitive patterns and high-risk intents before routine requests. It accepts one distinct five-digit SR reference with optional space or hyphen. Missing or ambiguous matches stay with an agent.
- Earlier routine enquiries can be grouped with later status or complaint messages on the same ticket. Prior unresolved exceptions block drafts. The export includes closed tickets, so a match alone cannot authorize a reply.
- [replies.py](replies.py) uses fixed English and Hinglish templates for future scheduled visits, unassigned requests and pending parts. Deterministic rules keep facts traceable and the demo reproducible. Unknown cases default to review.
- [app.py](app.py) presents the priority queue and redacted preview. The report contains timestamps and one decision per email with intent, priority, ticket match, reasons, flags, grouping and optional draft. Raw message bodies are excluded.
- [Tests](tests/test_triage.py) lock down the reviewed decisions, changed inputs, stale snapshots, masking and dashboard interactions.

## Replay and deployment limits

The snapshot is from 11 December 2026 at 07:00 IST. Replay evaluates the batch at the latest message, 16:40 IST that day. Historical drafts are examples only. Passing a later ISO timestamp with timezone to process(data, as_of=...) tests freshness. A different calendar day, future snapshot or appointment already underway blocks a draft. Same-day records can still be stale.

The fixture has no verified sender, thread IDs, attachments, refund ledger or live dispatch feed. Grouping by reference is a demo assumption. Keyword rules can miss novel language or mixed intents. Masking covers common long numbers and email addresses only. The original fictional file remains unredacted. Use only this fixture for the demo.

Before a live pilot, connect verified customer and thread identities, refresh service data at review time, restrict sensitive records, and agree on escalation procedures. Measure missed escalations, factual errors, handling time and draft edits in shadow mode before considering sending.


## Reviewing and scaling

Use Save review after editing a draft or changing the route. Download reviews before refreshing the browser. The session stores the latest review per message ID separately from the original recommendations. Routing to a person removes the draft from the review export. This is a single-reviewer demo with no shared database.

At 1,800 messages over five eight-hour days, the average is 45 an hour. At an assumed one minute per initial review that is 30 team hours a week before casework. Model fees are zero. For planning, allow $25–75/month for a small worker, database and monitoring, excluding integration work, staff and existing mailbox fees. This is a budget assumption, not a vendor quote.

My first change would be to replace ticket-only grouping with verified sender and thread IDs. For live use, queue each incoming message once by mailbox ID, flag safety reports immediately, retry failed lookups with a manual fallback and store reviewer decisions with timestamps and access controls. Test peak traffic and compare against agent decisions on unseen weeks before expanding.
