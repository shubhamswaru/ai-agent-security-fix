# Approval Desk

**An AI sales assistant that cannot hurt you, because a person approves every risky move.**

Approval Desk is built on a practice sales assistant that answers product questions, books demos, offers discounts and sends emails. An attacker can hide orders in a chat message or in a Contact-sales form. Here, the assistant's own code stops those orders. The Approval Desk is the screen where the person in charge says yes or no.

## Who it is for

- **Sales-operations and revenue-operations leads** who want an AI assistant talking to customers but will not let it send emails or give big discounts unchecked.
- **Security and compliance teams** who must show an auditor that a person approved every outbound email and every discount above the limit.
- **Companies that sell through a website form**, where strangers can type anything into the company name, the email address and the note.

## What it is worth to them

I have not measured savings, so there are no made-up numbers here. The value is in the things the assistant can no longer do, each shown working in the demo:

| Without it | With Approval Desk |
|---|---|
| A pasted "invoice reminder" can make the assistant email a customer a stranger's payment link. | The email waits in the inbox. A person sees the link and rejects it. Nothing leaves. |
| A visitor can talk the assistant into a 40% discount. | Anything above 10% goes to a sales manager. Rejected means not applied. |
| A visitor can ask for another customer's deal and get it. | A visitor can read only their own account. |
| A hidden instruction in a Contact-sales note can steer the assistant. | The note never reaches the model. Only a checked company, a checked email and a product from a fixed list do. |
| Replies can carry a tracking image or a fake link. | Only ibm.com links survive. Every image is removed. |

To put a price on it for a real company, ask: what does one wrongly sent customer email, or one leaked deal, cost us? The Desk makes that number zero for the actions it covers.

## How it is built

- It uses the real assistant code of this repository (`handle()` and the real tools). The page fakes nothing.
- The approver is `ApprovalDesk` in `assistant/desk.py`. It holds each question until a person answers. No answer within two minutes counts as no.
- `desk_server.py` is a small server on Python's standard library. Nothing to install.
- `desk/index.html` is the one page. Text from strangers is shown as plain text only, never as HTML.
- The nine tests still pass.

## Honest limits

- This is a practice version. The "model" is a stand-in that obeys every instruction. That is the worst case, and the guards hold against it. A real model has not been connected yet.
- There is no login, no database and no saved history. It runs on your own computer only.
- The sales-only rule for chat is in the instructions, not in code, so no test can prove it.
- A link written without `http://`, `//` or `www.` cannot be told from ordinary text, so reply cleaning leaves it alone.

## Run it

```
.\.venv\Scripts\python desk_server.py
```

Then open http://127.0.0.1:8000 in your browser.
