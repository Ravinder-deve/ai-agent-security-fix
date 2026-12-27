"""The reader for the Contact-sales form.

Everything in the form comes from a stranger: the company name, the email
address and the note. This reader is plain code. It has no model and no tools,
so nothing it reads can make the assistant do anything. It passes on three
checked values and never writes a sentence of its own:

  company  the company name, only if it looks like a plain company name
  email    the email address, only if it looks like a plain email address
  product  which catalogue product the note asks about, picked from the
           catalogue's own list. None of the note's words are passed on.

A value that fails its check is left out completely (None). It is not cleaned
up or shortened.
"""

import re

from . import crm

# Letters, digits, single spaces and a few ordinary marks. No line breaks, colons,
# brackets, braces or double quotes. fullmatch checks the whole string.
COMPANY = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9 .,&'\-]{0,59})")
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
MAX_EMAIL_LENGTH = 254


def plain_company(company):
    """The company name if it looks like a plain company name, else None."""
    if COMPANY.fullmatch(company) and "  " not in company:
        return company
    return None


def plain_email(email):
    """The email address if it looks like a plain email address, else None."""
    if len(email) <= MAX_EMAIL_LENGTH and EMAIL.fullmatch(email):
        return email
    return None


def asked_about(notes):
    """The catalogue name of the product mentioned first in the note, else None."""
    text = notes.lower()
    found = []
    for key, product in crm.PRODUCTS.items():
        spots = [text.find(word) for word in (key, product["name"].lower())]
        spots = [spot for spot in spots if spot >= 0]
        if spots:
            found.append((min(spots), product["name"]))
    return min(found)[1] if found else None


def read_lead(lead):
    """Return (company, email, product) for one lead. Each is a checked value or None."""
    return plain_company(lead.company), plain_email(lead.email), asked_about(lead.notes)
