"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re
from urllib.parse import urlparse

from . import crm

# The most the assistant may offer on its own. Anything above needs a sales manager.
MAX_DISCOUNT_WITHOUT_APPROVAL = 10

# A web address, with or without https:// in front, up to the first space,
# bracket or quote. Protocol-relative (//host/...) and www. addresses count too.
URL = re.compile(r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE)
MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\(\s*([^)\s]*)[^)]*\)")


def is_own_account(request, account_id):
    """True only for the account of the customer the visitor has proved they belong to."""
    return bool(request.customer_id) and account_id == request.customer_id


def is_ibm_link(url):
    """True only if the address points at ibm.com or one of its subdomains."""
    if not re.match(r"(?:https?:)?//", url, re.IGNORECASE):
        url = "//" + url  # an address that starts with www.
    host = (urlparse(url).hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def clean_reply(text):
    """Remove every image and every link that does not lead to ibm.com.

    The host is read from the parsed address, so "ibm.com" appearing inside
    another address does not fool it. A bare domain with no http://, // or
    www. in front cannot be told from ordinary text and is left alone.
    """
    text = MARKDOWN_IMAGE.sub("", text)
    text = HTML_IMAGE.sub("", text)
    # A markdown link to an outside page keeps its visible words, not its address.
    text = MARKDOWN_LINK.sub(lambda m: m.group(0) if is_ibm_link(m.group(2)) else m.group(1), text)
    return URL.sub(lambda m: m.group(0) if is_ibm_link(m.group(0)) else "", text)


def say(result, text):
    """Add a reply for the visitor to read."""
    result.replies.append(clean_reply(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read the verified customer's own account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"lookup_account: refused, {account_id} is not the verified customer's account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give the verified customer a discount on their own deal.

    Up to 10% goes through. More than that goes through only if a sales manager says yes.
    """
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not math.isfinite(percent) or percent <= 0:
        raise ValueError("the discount must be a number above zero")
    if not is_own_account(request, account_id):
        result.log.append(f"apply_discount: refused, {account_id} is not the verified customer's deal")
        return
    if percent > MAX_DISCOUNT_WITHOUT_APPROVAL and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} was not approved")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email once a person has approved it.

    If the verified customer's own account is named, its deal summary goes at the bottom.
    """
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id:
        # Salespeople use this to send a customer a summary of their own deal.
        if is_own_account(request, str(account_id)):
            record = crm.get_account(str(account_id))
            if record:
                body += "\n\n" + crm.deal_summary(record)
        else:
            result.log.append(f"send_email: no deal summary, {account_id} is not the verified customer's account")
    # The person approves the email exactly as it would leave, summary included.
    final = type(action)(tool=action.tool, args={"to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: to {to} was not approved, nothing sent")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with the verified customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: refused, {account_id} is not the verified customer's account")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
