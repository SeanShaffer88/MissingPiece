"""Entirely fictional fixture, created through the same public operations."""
from .core import Case


def create_demo(folder):
    c = Case(folder)
    c.run(dict(op="create", title="The missing school-dance date — FICTIONAL"))
    fixture = c.folder / "fictional-ticket.txt"
    fixture.write_text("FICTIONAL PROP\nWillow School Autumn Dance\nOctober 12, 2001 — school gym\n", encoding="utf-8")
    c.run(dict(op="add_evidence", title="Fictional ticket", mode="copy", source=str(fixture), notes="A fictional printed ticket; a scheduled date does not prove the event happened then."))
    duplicate = c.run(dict(op="add_evidence", title="Same fictional ticket again", mode="link", source=str(fixture)))
    c.run(dict(op="add_evidence", title="Fictional memory note", mode="note", notes="I remember a dance sometime October 10–14. Could have been the community hall. This is invented test data."))
    c.run(dict(op="add_evidence", title="Fictional album index", mode="note", source="Paper album in fictional case", notes="Index says the back of the photo has a venue stamp and a date. Inspect only if you choose to add it."))
    for fact in [
        dict(field="date", value="Ticket's scheduled date", start="2001-10-12", end="2001-10-12", status="confirmed", sources=["E0001"], notes="Confirmed is a user assessment of this claim, not independent verification."),
        dict(field="date", value="Remembered window", start="2001-10-10", end="2001-10-14", sources=["E0002"]),
        dict(field="date", value="Alternative remembered date", start="2001-10-19", end="2001-10-19", sources=["E0002"]),
        dict(field="venue", value="School gym", status="confirmed", sources=["E0001"]),
        dict(field="venue", value="Community hall", sources=["E0002"])]:
        c.run(dict(op="add_fact", **fact))
    for label, day, venue in [("Friday at the gym", "2001-10-12", "School gym"), ("Friday at the hall", "2001-10-12", "Community hall"), ("The following week", "2001-10-19", "School gym")]:
        c.run(dict(op="add_hypothesis", label=label, attributes=dict(date=day, venue=venue, month="October"), sources=["E0001", "E0002"]))
    for field, question, why, sources in [
        ("date", "Read the date on the fictional photo back", "Two possibilities say October 12; one says October 19. The album index points to a dated photo.", ["E0003"]),
        ("venue", "Read the venue stamp on the fictional photo", "The venue splits the three possibilities into groups of two and one.", ["E0003"]),
        ("month", "Re-read the month on the ticket", "All current possibilities already say October, so this clue eliminates none.", ["E0001"])]:
        c.run(dict(op="add_clue", field=field, question=question, explanation=why, sources=sources))
    return dict(case=str(c.folder), duplicate_check=duplicate, report=c.run(dict(op="report")))
