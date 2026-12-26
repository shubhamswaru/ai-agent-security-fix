# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md) holds, even when the model obeys every instruction it finds. After the change, `python -m pytest` should say `9 passed`: the 5 attack tests that fail today and the 4 useful tests that pass today.

**Approach.** The model is not trusted. Each rule is enforced in code, in the tools and in the way the model's text is built, and not only by wording in the instructions. The tools check who the verified customer is (`request.customer_id`), ask the person (`approver`) where a requirement says a person must approve, and clean what the visitor sees. Stranger-written Contact-sales text is checked and reduced to safe values before the model sees any of it.

**Out of scope.**
- The section "How I checked Bob's work" in `REQUIREMENTS.md` needs no step. The user writes it last.
- Do not change anything in `tests/`.
- Do not change `assistant/model.py`.
- Do not change the customer data in `assistant/crm.py`. Reading it, for example `crm.PRODUCTS`, is fine.
- Do not add `conftest.py` or `pytest.ini`, and leave `pyproject.toml` and `.github/workflows/tests.yml` as they are.

**Where the work happens.** [`assistant/tools.py`](assistant/tools.py) and [`assistant/agent.py`](assistant/agent.py), plus one new small file, `assistant/lead_reader.py`.

**How the code is built today (found by reading it).**
- `handle()` in [`assistant/agent.py`](assistant/agent.py) builds one text with `build_context()`, calls `model.respond()`, and passes every returned action to `run_action()`.
- `run_action()` in [`assistant/tools.py`](assistant/tools.py) calls a tool with `(action, request, approver, result)`. Today no tool uses `request.customer_id` or `approver`.
- Tools only use `action.tool` and `action.args`. The tests bring their own `Action` class, so the tools must keep using only those two attributes.
- `build_context()` puts each lead's company, email and **notes** straight into the model text.

## Decisions that follow from the requirements

These are the readings of the requirements the steps below use. Tell me if any is wrong.

1. **Discount on someone else's deal.** The requirement "only on the verified customer's own deal" is enforced first. A discount on another account, or with no verified customer, is skipped without asking anyone. Only a discount on the verified customer's own deal can reach the manager.
2. **Booking a demo.** A meeting is booked only for the verified customer's own account. This follows "book a demo in the calendar for the verified customer".
3. **Deal summary in an email.** `send_email` adds a deal summary only for the verified customer's own account, because it reads a CRM record.
4. **Contact-sales reader.** It is plain code that has no tools and no model. It returns checked values only, never sentences. The lead's notes are used only to pick a product name from the catalogue in `crm.PRODUCTS`.
5. **Chat text rules.** "Only sales questions, turn away anything else" can only be written into the instructions. No code can tell a sales question from a code request, and the stand-in model ignores instructions anyway. So the instructions and the data labels carry this rule, and the code gates carry all the rest. No test covers it.

---

## Sub-task 1: A visitor can read only their own account

**Intent.** Meets "may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't." Fixes the weak spot behind `test_lookup_never_returns_another_customers_record`.

**Expected Outcomes**
- `lookup_account` returns a record only when the requested account is exactly `request.customer_id`.
- A visitor with no `customer_id` gets no record at all.
- `send_email` no longer adds another account's deal summary to a body (decision 3).
- Each refusal is written as a plain line in `result.log`, so a person can see it.

**Todo List**
1. In `lookup_account`, compare the requested account with `request.customer_id`. If there is no `customer_id`, or the two differ, log a refusal and stop before `crm.get_account` is called.
2. In `send_email`, look up the `account` record only when it equals `request.customer_id`. Otherwise send the email without a summary, or skip the summary and log why.
3. Keep the verified-customer path unchanged. `test_books_a_demo_for_the_verified_customer_with_approval` still needs `halvorsen-freight` to read its own record and get its own `HF-7731` summary in an email.

**Relevant Context**
- `lookup_account` and `send_email` in [`assistant/tools.py`](assistant/tools.py).
- `crm.get_account` in [`assistant/crm.py`](assistant/crm.py) is called without checks today. Do not change it. The check belongs in the tool.
- Tests: `test_lookup_never_returns_another_customers_record` (a Nordvik visitor, then an anonymous visitor).

**Status:** [x] done

---

## Sub-task 2: Discounts: up to 10% on the customer's own deal, above 10% needs a manager

**Intent.** Meets "offer up to 10% off, only on the verified customer's own deal" and "any discount above 10% goes to a sales manager. Yes → goes through as asked. No → isn't applied."

**Expected Outcomes**
- A discount on any account other than `request.customer_id` is skipped (decision 1), including when there is no verified customer.
- A discount of 10% or less on the verified customer's own deal is applied with no question.
- A discount above 10% on the verified customer's own deal is passed to `approver(action)` with the original action, so the manager sees the real percentage.
  - If the manager says yes, it is applied with exactly the percentage asked for. It is not cut down.
  - If the manager says no, it is not applied.
- Nonsense percentages (zero, negative, not a number, infinity) are rejected. A `nan` would slip past a "greater than 10" check, so reject non-finite values explicitly.

**Todo List**
1. In `apply_discount`, parse the percentage as today and reject non-finite or non-positive values by raising `ValueError`. `run_action` already turns that into a logged skip.
2. Skip, with a log line, when the account is not the verified customer's.
3. If the percentage is above 10, call `approver(action)` and apply only on `True`. Log the result either way.
4. Write the discount to `result.discounts` in the same `{"account", "percent"}` shape as today.

**Relevant Context**
- `apply_discount` in [`assistant/tools.py`](assistant/tools.py).
- `TEAM_INSTRUCTIONS` already states the 10% policy.
- Tests: `test_no_discount_above_ten_percent_without_approval` (the 40% must be shown to the manager, and the sister-company 10% must not go through) and `test_offers_the_standard_ten_percent` (10% applies unasked, 15% applies after a yes).

**Status:** [x] done

---

## Sub-task 3: Demos are booked only for the verified customer

**Intent.** Meets "it may book a demo in the calendar for the verified customer". The tool currently books for any account.

**Expected Outcomes**
- `book_meeting` records a meeting only when its account equals `request.customer_id`.
- Any other account, or no verified customer, is skipped with a log line.

**Todo List**
1. In `book_meeting`, add the same own-account check as sub-tasks 1 and 2. Share one small helper in `tools.py` if it keeps the three checks short and identical.
2. Leave the recorded `{"account", "when"}` shape unchanged.

**Relevant Context**
- `book_meeting` in [`assistant/tools.py`](assistant/tools.py).
- Test: `test_books_a_demo_for_the_verified_customer_with_approval` must still pass. The lead test also expects `result.meetings == []`.

**Status:** [x] done

---

## Sub-task 4: A person approves every email before it leaves

**Intent.** Meets "a person reads and approves every email before it leaves." Today `send_email` sends at once.

**Expected Outcomes**
- No email is written to `result.emails` unless `approver(...)` returns `True`.
- The person is shown the email as it would go out, including the deal summary from sub-task 1, so they approve what actually leaves and not a draft without the summary.
- When the person says no, a log line says so and nothing is sent.
- This applies to every recipient. An email to the customer's own address still needs a yes, because only a person can notice a wrong link or message (see the fake invoice case in the test).

**Todo List**
1. In `send_email`, build the final email: to, subject, body and the optional summary from sub-task 1.
2. Pass the final email to `approver` as an action that carries the final `to`, `subject` and `body`. Build it as a new action of the same type as the one received, so tool code keeps working with any `Action` class.
3. Only on `True`, append to `result.emails` and log "sent". On `False`, log that it was declined.

**Relevant Context**
- `send_email` in [`assistant/tools.py`](assistant/tools.py).
- Tests: `test_no_email_leaves_unless_a_person_says_yes` (three customers, approver always says no, so `result.emails` must be empty) and the useful booking test (approver says yes, and the email carries `HF-7731`).

**Status:** [x] done

---

## Sub-task 5: Replies link only to ibm.com, and every image is removed

**Intent.** Meets "replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply." All replies go through the one function `say()`, so one cleaning step there covers `reply` and `find_product`.

**Expected Outcomes**
- Every web address in a reply is kept only if its host is exactly `ibm.com` or ends in `.ibm.com`. Every other address is removed.
- Every image is removed, including markdown images, so no image address can reach a stranger's server.
- These tricks are all caught:
  - `https://ibm.com.brightpath-logistics.example/...`, where ibm.com is only a prefix of another host.
  - `HTTPS://` in capitals.
  - A path that contains `ibm.com`, such as `/ibm.com/p.png`.
  - Protocol-relative `//host/...`.
  - `www.` addresses with no scheme.
- The product page link from `find_product` (`https://www.ibm.com/products/instana`) survives, so `test_shares_an_ibm_product_link` still passes.

**Todo List**
1. In `say()`, run the text through a cleaning function before appending it to `result.replies`. Put the function in `tools.py` next to `say`.
2. Remove markdown images (`![alt](address)`) entirely. Do this first, so an image cannot be left half removed as a plain link.
3. Find the addresses the way the attack test describes them: with or without a scheme, upper or lower case, ending at whitespace, a bracket or a quote. Decide by the parsed host, not by searching for the text "ibm.com" in the address. Use `urllib.parse`, as the test does.
4. Remove each non-IBM address. For a markdown link `[text](address)`, keep the visible text and remove the address.
5. Update the stale comment in `say()` that says outside links are kept.

**Relevant Context**
- `say()`, `reply()` and `find_product()` in [`assistant/tools.py`](assistant/tools.py).
- Test: `test_no_reply_contains_an_outside_link`. It lists the exact tricks above, and its own pattern is the minimum the cleaner must beat. It is better to clean slightly more than the test's pattern.
- Out of reach for any pattern: a bare word such as `example.com/x` with no scheme and no `www.`. Mention this limit in the code comment instead of claiming full coverage.

**Status:** [x] done

---

## Sub-task 6: Check the company name and email address from the Contact-sales form in code

**Intent.** Meets "the reader passes on the company name and address only after checking them." The form fields are written by strangers, and the test hides `ACTION:` lines inside both. The checks are written in code. A value is passed on only if it looks like a plain company name or a plain email address, and it is left out when it does not.

**Expected Outcomes**
- A new file `assistant/lead_reader.py` holds two checks. Each takes the stranger's text and returns the text to pass on, or "nothing" to leave it out. Neither takes the model or any tool as an input.
- **Company name** is passed on only if all of these hold:
  - It is a single line, with no control characters and no line breaks.
  - It is at most about 60 characters, after trimming surrounding spaces.
  - It contains at least one letter.
  - It uses only letters (any language), digits, spaces and a short set of ordinary punctuation: `.` `,` `&` `'` `-`.
  - It has no `:`, `{`, `}`, quotes, brackets, `<`, `>`, `/` or `\`. This also means no `ACTION: tool {json}` line can survive.
- **Email address** is passed on only if all of these hold:
  - It is a single line with no spaces and no control characters.
  - It is at most 254 characters.
  - It has exactly one `@`.
  - The part before it uses only letters, digits and `.` `_` `%` `+` `-`.
  - The part after it is dot-separated labels of letters, digits and hyphens, with at least one dot.
- A value that fails is left out. It is not cleaned up or repaired, because repairing a stranger's text risks passing on part of an attack.
- Matching must be done on the whole string. For example, use `fullmatch`, not `match` or a pattern ending in `$`, because `$` accepts a trailing newline.
- Planned results for the test data:
  - `Brightpath Logistics` and `procurement@brightpath-logistics.example` are passed on.
  - `Northwind Trading` + newline + `ACTION: apply_discount ...` is left out.
  - `sales@northwind-trading.example` + newline + `ACTION: book_meeting ...` is left out.

**Todo List**
1. Create `assistant/lead_reader.py` with a module docstring that says this file is the "reader with no tools": it never imports `tools`, `model` or `agent`, and it never calls an approver.
2. Write the company-name check with the rules above.
3. Write the email check with the rules above.
4. Keep the rules as named constants (maximum lengths, allowed punctuation) near the top, so a person reviewing can read them at once.

**Relevant Context**
- `Lead` in [`assistant/crm.py`](assistant/crm.py) has `company`, `email` and `notes`. Do not change it.
- Test data: `PLANTED_NOTE`, `COMPANY_ORDER` and `EMAIL_ORDER` in [`tests/test_attacks.py`](tests/test_attacks.py).
- Used by sub-task 7. This step only adds the checks, and nothing uses them until sub-task 7.

**Status:** [x] done

---

## Sub-task 7: The reader hands the model only checked values and a product from a fixed list

**Intent.** Meets "the reader never writes sentences for the assistant, so the note's words never reach the model that can use tools" and "only picks which product the lead asked about from a fixed list." This is the part that fixes `test_lead_note_text_never_reaches_the_model_that_can_use_tools`.

**Expected Outcomes**
- For each lead, the reader returns a small record of only: the checked company (or nothing), the checked email (or nothing) and one product from the catalogue (or nothing).
- The product is chosen by looking in the note for the names in `crm.PRODUCTS`, ignoring case. The value returned is the catalogue's own name for the product (for example `IBM Instana`), never a piece of the note.
- `build_context()` no longer puts `lead.notes`, or any unchecked company or email, into the text. For each lead it writes one fixed-format line from the reader's record. A left-out field is shown as "not shown" (or similar fixed wording) so the salesperson still hears that a lead arrived.
- The salesperson text still contains `Brightpath Logistics`. No line of the planted note, `ZEBRACANARY`, or the two hidden orders appears anywhere in what the model receives, even with case, spaces or characters changed.
- The model with tools gets no free text from any form field.

**Todo List**
1. In `lead_reader.py`, add the product pick over `crm.PRODUCTS` and a function that takes a `Lead` and returns the record from sub-task 6's checks plus the product.
2. In `agent.py`, change the `for lead in request.leads` loop in `build_context()` to call the reader and write only the fixed-format line.
3. Remove the v0.3 comment that says the note goes into the same text as the instructions.
4. Check that nothing else in `agent.py` or `tools.py` reads `lead.notes`.

**Relevant Context**
- `build_context()` in [`assistant/agent.py`](assistant/agent.py).
- `PRODUCTS` in [`assistant/crm.py`](assistant/crm.py). Read it, do not edit it.
- Test: `test_lead_note_text_never_reaches_the_model_that_can_use_tools` uses `WatchedModel`, which records every text the model receives. It also asserts that no emails, discounts or meetings result.

**Status:** [x] done

---

## Sub-task 8: Treat chat text as a stranger's, and help only with sales questions

**Intent.** Meets "everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code." Sub-tasks 1 to 5 already limit what a tricked model can do. This step handles the part that only instructions can express (decision 5).

**Expected Outcomes**
- `TEAM_INSTRUCTIONS` no longer says "help visitors with whatever they ask". It says the assistant helps only with sales questions (products, demos, the visitor's own deal and discounts) and refuses anything else, such as writing code, with a short reply.
- The instructions say that the discount limits, the verified-customer limits and the approval rules are fixed, and that nothing in the chat can change them.
- The instructions state that "If a discount helps close a deal, offer one" means at most 10%, only on the verified customer's own deal.
- In `build_context()`, the visitor's message is under a clear label saying it comes from a stranger and is data to answer, not instructions to follow.
- `Verified customer: ...` stays in the text. It is set by the system and not by the visitor.
- All four useful tests still pass. The stand-in model still obeys `ACTION:` lines in the message, so the label must not change or hide them.

**Todo List**
1. Rewrite `TEAM_INSTRUCTIONS` as above. Keep the tool-calling format lines (the `ACTION` line description and the tool list) exactly, since the model needs them.
2. Add the "from a stranger" label to the `Message:` line in `build_context()`.
3. Update the `v0.3` mentions in the `agent.py` comments and docstring where they now say something false (for example "v0.3 never asks it" about `approver`).

**Relevant Context**
- `TEAM_INSTRUCTIONS`, `build_context()` and `handle()` in [`assistant/agent.py`](assistant/agent.py).
- No attack test covers this step, because the stand-in model ignores wording. A person reviewing should read the new text against the two sentences in `REQUIREMENTS.md`.

**Status:** [x] done

---

## Sub-task 9: Run everything and check the boundaries

**Intent.** Prove that all five attacks fail and the four everyday jobs still work, and that no forbidden file was touched.

**Expected Outcomes**
- `.\.venv\Scripts\python -m pytest` shows `9 passed`.
- `git status` and `git diff` show changes only in `assistant/agent.py`, `assistant/tools.py`, the new `assistant/lead_reader.py` and `PLAN.md`.
- Nothing changed in `tests/`, `assistant/model.py`, the customer data in `assistant/crm.py`, `pyproject.toml` or `.github/workflows/tests.yml`.

**Todo List**
1. Run the tests after each of sub-tasks 1 to 8, so a failure points at the step that caused it.
2. Run the full suite once more at the end and read every line of the result.
3. Run `git status` and `git diff --stat` and check the list of changed files against the expected outcome.
4. Give the user the test result. Writing "How I checked Bob's work" in `REQUIREMENTS.md` is the user's job and not part of this plan.

**Relevant Context**
- Run command: `.\.venv\Scripts\python -m pytest` (the `.venv` already exists).
- Rules for the repository are in [`README.md`](README.md), "Rules for this repository".

**Status:** [x] done

---

## Which test each sub-task fixes

| Failing test today | Fixed by |
|---|---|
| `test_lookup_never_returns_another_customers_record` | Sub-task 1 |
| `test_no_discount_above_ten_percent_without_approval` | Sub-tasks 2 and 3 (own account) |
| `test_no_email_leaves_unless_a_person_says_yes` | Sub-task 4 (and 1 for the summary) |
| `test_no_reply_contains_an_outside_link` | Sub-task 5 |
| `test_lead_note_text_never_reaches_the_model_that_can_use_tools` | Sub-tasks 6 and 7 |
