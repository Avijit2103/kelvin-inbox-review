"""Only render validated service facts."""
def render(ticket, language, visit=None):
    ref = ticket["ticket"]
    if visit:
        start, end = visit
        date = start.strftime("%d %B %Y")
        times = f"{start:%I:%M %p} - {end:%I:%M %p} IST"
        en = f"Our latest record shows a visit for {ref} on {date}, during the {times} window."
        hi = f"Hamare record ke mutabik, {ref} ki visit {date} ko {times} ke liye scheduled hai."
    elif ticket["status"] == "unassigned":
        en = f"A technician has yet to be assigned to {ref}. No visit date is recorded."
        hi = f"{ref} ke liye abhi technician assign nahi hua hai. Visit ki date abhi tay nahi hai."
    elif ticket["status"] == "awaiting_part":
        en = f"We're waiting for a part for {ref}. No visit date is recorded yet."
        hi = f"{ref} ke liye part ka intezaar hai. Visit ki date abhi tay nahi hai."
    else:
        raise ValueError("Unsupported status")
    message = "Namaste,\n\n" + hi if language == "hinglish" else "Hi,\n\n" + en
    return message + "\n\nKelvin Home Appliances Support"
