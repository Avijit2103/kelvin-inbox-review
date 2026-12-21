from collections import Counter

import streamlit as st

from triage import PRIVATE, load, process, serialize, timestamp

st.set_page_config(page_title="Kelvin | Support inbox", layout="wide")
labels = {"human_review": "Human review", "suggested_reply": "Drafts",
          "consolidated": "Consolidated", "non_support": "Non-support"}
actions = {
    "product_safety": "Escalate immediately to product safety support.",
    "complaint": "Ask the service lead to verify visit history and contact the customer.",
    "misconduct": "Refer the allegation to a supervisor for investigation.",
    "warranty_documents": "Use the restricted warranty queue to verify documents.",
    "refund": "Check the order and payment records with billing.",
    "cancellation": "Verify ownership and check with dispatch before making changes.",
    "installation": "Check installation eligibility and booking instructions.",
    "vendor_invoice": "Route to accounts payable.",
    "sales": "Route to business enquiries.",
}
data = load()
report = process(data)
rows = report["results"]
messages = {m["id"]: m for m in data["inbox"]}
tickets = {t["ticket"]: t for t in data["open_tickets_export"]["tickets"]}
counts = Counter(r["decision"] for r in rows)
st.caption("KELVIN HOME APPLIANCES   /   CUSTOMER OPERATIONS")
st.title("Support inbox")
st.warning(f"Historical replay · {timestamp(report['evaluated_at']):%d %b %Y, %H:%M} IST   |   "
           f"Ticket snapshot at {timestamp(report['exported_at']):%H:%M} IST. "
           "Verify ownership and refresh ticket details before using any draft.")
for col, (name, value) in zip(st.columns(5), [("Received", len(rows))] +
                              [(v, counts[k]) for k, v in labels.items()]):
    col.metric(name, value, border=True)

queue, detail = st.columns([2, 3], gap="large")
with queue:
    choice = st.selectbox("Queue", ["All messages", *labels.values()])
    items = [r for r in rows if choice in ("All messages", labels[r["decision"]])]
    items.sort(key=lambda r: (["urgent", "high", "normal"].index(r["priority"]),
                              list(labels).index(r["decision"])))
    by_id = {r["email_id"]: r for r in items}

    def title(mid):
        row = by_id[mid]
        prefix = row["priority"].upper() if row["priority"] != "normal" else labels[row["decision"]]
        return f"{mid} · {prefix} · {row['intent'].replace('_', ' ')}"

    selected = st.radio("Messages by priority", list(by_id), format_func=title, key=choice)

with detail:
    st.download_button("Download all decisions · JSON", serialize(report),
                       "results.json", "application/json")
    if not selected:
        st.info("No messages in this queue.")
        st.stop()
    r = by_id[selected]
    mail = messages[selected]
    with st.container(border=True):
        st.caption(f"{selected}   /   {timestamp(mail['received']):%H:%M} IST   /   {r['priority'].upper()}")
        st.subheader(PRIVATE.sub("[redacted]", mail["subject"]))
        st.text(PRIVATE.sub("[redacted]", mail["body"]))
        if r["ticket_found"]:
            t = tickets[r["ticket_id"]]
            st.caption("SERVICE RECORD")
            st.text(" · ".join(str(v) for v in (t["ticket"], t["product"], t["status"],
                                                t["visit_date"], t["slot"]) if v))
        history = [x["email_id"] for x in rows if x["superseded_by"] == selected]
        if history:
            st.caption("Earlier messages · " + ", ".join(history))
        st.divider()
        st.subheader(labels[r["decision"]])
        st.text(" · ".join(code.replace("_", " ").capitalize() for code in r["reason_codes"]))
        if r["suggested_reply"]:
            st.caption("AGENT APPROVAL REQUIRED")
            st.text(r["suggested_reply"])
        elif r["superseded_by"]:
            st.info("Review with " + r["superseded_by"])
        else:
            show = st.error if r["priority"] == "urgent" else st.info
            show(actions.get(r["intent"], "Verify the full reference and current service record."))

    reviews = st.session_state.setdefault("reviews", {})
    previous = reviews.get(selected, {})
    options = ["Keep recommendation", "Route to agent", "Escalate urgently"]
    with st.form("review_" + selected):
        outcome = st.radio("Agent decision", options,
                           index=options.index(previous.get("outcome", options[0])))
        if r["suggested_reply"]:
            draft = st.text_area("Edit draft", previous.get("draft") or r["suggested_reply"],
                                 height=170)
        note = st.text_input("Correction or reason", previous.get("note", ""))
        if st.form_submit_button("Save review"):
            entry = {"outcome": outcome, "note": PRIVATE.sub("[redacted]", note)}
            if r["suggested_reply"] and outcome == options[0]:
                entry["draft"] = PRIVATE.sub("[redacted]", draft)
            reviews[selected] = entry
            st.success("Saved for this session. Nothing sent.")
    st.caption(f"{len(reviews)} of {len(rows)} reviewed · Download before closing this session.")
    st.download_button("Download reviews", serialize(reviews), "reviews.json", "application/json")
