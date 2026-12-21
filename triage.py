"""Offline batch replay. No network calls or mailbox actions."""
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from replies import render

ROOT = Path(__file__).resolve().parent
IST = timezone(timedelta(hours=5, minutes=30))
REF = re.compile(r"\bsr[- ]?([0-9]+)\b", re.I)
PRIVATE = re.compile(r"(?<!\w)\+?(?:\d[ -]?){9,}\d\b|[\w.+-]+@[\w.-]+")
RULES = [
    ("product_safety", "urgent", r"burning|smoke|electric shock|fire\b|sparks?"),
    ("misconduct", "high", r"rude|cash|misconduct|behaviour"),
    ("complaint", "high", r"consumer forum|lawyer|leak|disappointed|third mail|complaint"),
    ("warranty_documents", "high", r"aadhaar|aadhar|warranty|attach"),
    ("cancellation", "normal", r"cancel|reschedule"),
    ("refund", "normal", r"refund|money back|returned"),
    ("installation", "normal", r"install"),
    ("vendor_invoice", "normal", r"payment reminder|overdue"),
    ("sales", "normal", r"partnership|sales pitch"),
]


def load():
    return json.loads((ROOT / "data/client-inbox.json").read_text(encoding="utf-8"))


def timestamp(value):
    dt = datetime.fromisoformat(value)
    if not dt.tzinfo:
        raise ValueError("Timezone required")
    return dt.astimezone(IST)


def classify(mail, tickets):
    text = (mail["subject"] + " " + mail["body"]).lower()
    refs = REF.findall(text)
    ref = "SR-" + refs[0] if len(set(refs)) == 1 and len(refs[0]) == 5 else None
    ticket = tickets.get(ref)
    lang = "hinglish" if re.search(r"\b(kab|mera|batao|aayega)\b", text) else "en"
    flags = []
    if PRIVATE.search(text) or re.search("aadhaar|aadhar", text):
        flags.append("sensitive_identifier")
    if "attach" in text:
        flags.append("attachments_unavailable")
    row = dict(email_id=mail["id"], language=lang, ticket_id=ref,
               ticket_found=bool(ticket), ticket_status=ticket and ticket["status"],
               decision="human_review", priority="normal", intent="unknown",
               reason_codes=[], risk_flags=flags, superseded_by=None,
               suggested_reply=None, requires_approval=True)
    for intent, priority, pattern in RULES:
        if re.search(pattern, text):
            row.update(intent=intent, priority=priority, reason_codes=[intent, *flags])
            if intent in ("vendor_invoice", "sales") and not flags and not refs:
                row["decision"] = "non_support"
            return row
    if flags:
        row.update(priority="high", reason_codes=flags.copy())
    elif not re.search(r"\b(status|scheduled|when|tomorrow|date|update|technician|kab|still nobody)\b", text):
        row["reason_codes"] = ["unsupported_request"]
    else:
        row["intent"] = "service_status"
        if len(set(refs)) > 1:
            row["reason_codes"] = ["multiple_references"]
        elif not ref:
            row["reason_codes"] = ["incomplete_or_missing_reference"]
        elif not ticket:
            row["reason_codes"] = ["missing_from_export"]
    return row


def evaluate(row, ticket, snapshot, cutoff):
    status = ticket["status"]
    date, slot = ticket.get("visit_date"), ticket.get("slot")
    visit = None
    if snapshot.date() != cutoff.date() or snapshot > cutoff:
        row["reason_codes"] = ["refresh_snapshot"]
        return
    if status == "scheduled":
        try:
            start, end = slot.split("-")
            visit = [datetime.strptime(f"{date} {t}", "%Y-%m-%d %H:%M").replace(tzinfo=IST)
                     for t in (start, end)]
            if visit[1] <= visit[0]:
                raise ValueError
        except (ValueError, AttributeError, TypeError):
            row["reason_codes"] = ["invalid_schedule"]
            return
        if visit[0] <= cutoff:
            row.update(priority="high", reason_codes=["verify_with_dispatch"])
            return
    elif status not in ("unassigned", "awaiting_part") or date or slot:
        row["reason_codes"] = ["unsupported_or_inconsistent_status"]
        return
    row.update(decision="suggested_reply", reason_codes=["exact_ticket_match", status],
               suggested_reply=render(ticket, row["language"], visit))


def process(data, as_of=None):
    export = data["open_tickets_export"]
    snapshot = timestamp(export["exported_at"])
    tickets = {t["ticket"]: t for t in export["tickets"]}
    inbox = sorted(data["inbox"], key=lambda m: timestamp(m["received"]))
    if not inbox or len({m["id"] for m in inbox}) != len(inbox) or len(tickets) != len(export["tickets"]):
        raise ValueError("Expected nonempty inbox and unique email and ticket IDs")
    latest = timestamp(inbox[-1]["received"])
    cutoff = timestamp(as_of) if as_of else latest
    if cutoff < latest:
        raise ValueError("Cutoff precedes inbox")
    rows = [classify(m, tickets) for m in inbox]
    groups = defaultdict(list)
    for row in rows:
        if row["ticket_found"]:
            groups[row["ticket_id"]].append(row)
    for ref, group in groups.items():
        last = group[-1]
        # Only routine enquiries can be superseded. Preserve all escalations.
        for row in group[:-1]:
            if not row["reason_codes"] and last["intent"] in ("service_status", "complaint"):
                row.update(decision="consolidated", superseded_by=last["email_id"],
                           reason_codes=["later_contact"])
        if not last["reason_codes"]:
            if any(r["decision"] == "human_review" for r in group[:-1]):
                last.update(priority="high", reason_codes=["prior_unresolved_issue"])
            else:
                evaluate(last, tickets[ref], snapshot, cutoff)
    return dict(mode="historical_replay", exported_at=snapshot.isoformat(),
                evaluated_at=cutoff.isoformat(), results=rows)


def serialize(report):
    return json.dumps(report, indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    path = ROOT / "output/results.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(serialize(process(load())), encoding="utf-8")
    print(path)
