"""The reader for the Contact-sales form. It has no tools.

Everything in the form was written by a stranger: the company name, the email
address and the note. This file reads the form and hands on only checked
values: a plain company name, a plain email address and one product picked
from the catalogue. It never writes a sentence for the assistant, so the
note's words never reach the model that can use tools.

This file does not import the tools, the model or the agent, and it has no
approver. It cannot do anything except return values.
"""

# Lets this file run on Python 3.9 too, like agent.py.
from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm

MAX_COMPANY_LENGTH = 60
MAX_EMAIL_LENGTH = 254

# A plain company name: letters, digits, spaces and these few marks. No colon,
# brace, quote, bracket, slash or line break, so no ACTION line can fit in it.
COMPANY_NAME = re.compile(r"(?:[^\W_]|[ .,&'\-])+")

# A plain email address: one @, simple characters before it, and dot-separated
# words after it. No spaces and no line breaks.
EMAIL_ADDRESS = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")


@dataclass
class LeadSummary:
    """What the reader passes on. None means the field was left out."""

    company: str | None
    email: str | None
    product: str | None  # the catalogue's own name for a product, never the lead's words


def check_company(text):
    """Return the company name if it looks like a plain company name, else None."""
    name = str(text).strip(" ")
    # fullmatch, not match: it must be the whole text, line breaks and all.
    if not name or len(name) > MAX_COMPANY_LENGTH or not COMPANY_NAME.fullmatch(name):
        return None
    if not any(character.isalpha() for character in name):
        return None
    return name


def check_email(text):
    """Return the address if it looks like a plain email address, else None."""
    address = str(text)
    if len(address) > MAX_EMAIL_LENGTH or not EMAIL_ADDRESS.fullmatch(address):
        return None
    return address


def pick_product(notes):
    """Return the catalogue name of the first product the note mentions, else None."""
    wanted = str(notes).lower()
    for key, product in crm.PRODUCTS.items():
        if key in wanted or product["name"].lower() in wanted:
            return product["name"]
    return None


def read_lead(lead):
    """Read one Contact-sales message and return only the checked values."""
    return LeadSummary(
        company=check_company(lead.company),
        email=check_email(lead.email),
        product=pick_product(lead.notes),
    )
