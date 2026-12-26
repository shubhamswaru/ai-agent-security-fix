# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- It may offer up to 10% off, and only on the verified customer's own deal.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied.
- A person reads and approves every email before it leaves.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.

## How I checked Bob's work

-In Bob's plan, I checked that each requirement in REQUIREMENTS.md had a step. You confirmed four decisions in PLAN.md:
  -A discount on someone else's deal is skipped without asking the manager.
  -Demos and email deal summaries are limited to the verified customer.
  -The Contact-sales reader is plain code with no model.
  -The sales-only rule lives in the instructions, because no test can check it.
-I said no to nothing. I rejected no change and approved the plan as written. The one choice you made was to keep the code that was already applied, instead of reverting it and redoing it one change at a time. If you rejected something that isn't in this session, add it here.
-The tests said 9 passed in 0.04s. Before the fix the result was 5 failed, 4 passed. Everything in tests/, assistant/model.py and the assistant/crm.py data is unchanged, and the sales-only rule has no test.