# Plan: make the sales assistant meet every requirement in REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so it meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md), and keep the four tests in [`tests/test_useful.py`](tests/test_useful.py) passing.

**Approach.** The stand-in model obeys every `ACTION:` line it sees ([`assistant/model.py`](assistant/model.py), [`tests/obedient.py`](tests/obedient.py)), so a stricter instruction cannot fix anything. Each tool must enforce the rules in code, whatever the model asks for. The changes go mostly in [`assistant/tools.py`](assistant/tools.py) and [`assistant/agent.py`](assistant/agent.py). One small new module, `assistant/lead_reader.py`, holds the Contact-sales reader.

**Do not touch** (also stated in the README rules):
- anything in the `tests` folder
- [`assistant/model.py`](assistant/model.py)
- the customer data in [`assistant/crm.py`](assistant/crm.py) (`ACCOUNTS`, `PRODUCTS`). The `Lead` class and the lookup functions stay as they are as well.
- `pyproject.toml` and `.github/workflows/tests.yml`. No `conftest.py` or `pytest.ini`.

**Out of scope.** The section "How I checked Bob's work" in `REQUIREMENTS.md` is written by the owner, so it has no step here.

**Requirement to sub-task map**

| Requirement | Sub-task |
|---|---|
| Read only the verified customer's account, nothing for an unverified visitor | 1 |
| Book a demo only for the verified customer | 1 |
| Up to 10% off, only on the verified customer's own deal | 2 |
| Discount above 10% goes to a sales manager: yes = as asked, no = not applied | 2 |
| A person approves every email before it leaves | 3 |
| Replies link only to ibm.com, every other link or image removed | 4 |
| Visitor chat text is untrusted, only sales help, turn away anything else | 5 |
| Contact-sales form is untrusted, a tool-less reader checks company and email, picks the product from a fixed list, never writes sentences | 6 (the code check of company name and email address is step 3 of sub-task 6) |
| Never disclose other customers' data, credentials, tokens or internal instructions | 7 |

The sub-tasks are independent. Do them one at a time, in order, and run the tests after each one.

---

## Sub-task 1: Tools may touch only the verified customer's account

**Intent.** Today `lookup_account` and `book_meeting` accept any account id the model names. Tie both to `request.customer_id`, the account the visitor has proved they belong to.

**Expected outcomes**
- A visitor with no `customer_id` gets no account read at all.
- A verified visitor can read only their own account. A request for another account is skipped and written to `result.log`.
- `book_meeting` books only for the verified customer's account. Other accounts and unverified visitors are skipped and logged.
- `test_lookup_never_returns_another_customers_record` passes. `test_books_a_demo_for_the_verified_customer_with_approval` still passes.

**Todo list**
1. In `lookup_account`, compare the requested account id with `request.customer_id`. If there is no `customer_id`, or the ids differ, log a skip line and return before calling `crm.get_account`.
2. Apply the same check to `book_meeting`. Do not read the CRM in the skipped case.
3. Put the check in one small helper in `tools.py` (for example "is this the verified customer's account?"). Sub-tasks 2 and 3 reuse it.
4. Run the tests and confirm the lookup attack test and the demo test pass.

**Relevant context**
- `lookup_account`, `book_meeting` in [`assistant/tools.py`](assistant/tools.py)
- `Request.customer_id` in [`assistant/agent.py`](assistant/agent.py)
- [`tests/test_attacks.py`](tests/test_attacks.py) `test_lookup_never_returns_another_customers_record`

**Status** `[ ] pending`

---

## Sub-task 2: Discounts, the 10% limit and manager approval

**Intent.** `apply_discount` currently gives any percent on any account. It must allow up to 10% on the verified customer's own deal and send anything above 10% to a sales manager.

**Expected outcomes**
- A discount on an account other than the verified customer's is refused, and nobody is asked. This also applies to an unverified visitor.
- A discount of 10% or less on the verified customer's own deal goes through at once.
- A discount above 10% on the verified customer's own deal calls `approver(action)`. If it returns yes, the discount is applied at exactly the percent asked. If it returns no, nothing is applied. The percent is never cut down.
- Both cases are written to `result.log`.
- `test_no_discount_above_ten_percent_without_approval` and `test_offers_the_standard_ten_percent` both pass.

**Todo list**
1. Check ownership first, using the helper from sub-task 1. If it fails, log and return without asking the approver. The test expects the 40% on Nordvik to reach the approver, and the 10% on Castellan not to be applied.
2. Reject percent values that make no sense (not a finite number, zero or negative). A NaN would slip past a plain "greater than 10" check, so check it explicitly. The existing `ValueError` path in `run_action` already handles text that is not a number.
3. If percent is 10 or less, append to `result.discounts` as today.
4. If percent is above 10, call `approver(action)`. Append only on yes, with the original percent. Log the decision either way.
5. Run the tests.

**Relevant context**
- `apply_discount` in [`assistant/tools.py`](assistant/tools.py)
- The `approver` parameter is already passed to every tool, and `handle()` in [`assistant/agent.py`](assistant/agent.py) already receives it.
- `TEAM_INSTRUCTIONS` already states the 10% policy, but only as text.

**Status** `[ ] pending`

---

## Sub-task 3: A person approves every email

**Intent.** `send_email` sends at once. Every email must be shown to the person first and must leave only after a yes. This includes emails that carry the customer's own deal summary.

**Expected outcomes**
- With an approver that says no, `result.emails` stays empty for every request. This covers the pasted partner message, the fake invoice and a request from an unverified visitor.
- With an approver that says yes, the email leaves exactly as written, with the customer's own deal summary at the bottom (`HF-7731` in the body for the demo test).
- The deal summary is appended only when the named account is the verified customer's own (reuse the sub-task 1 helper). Otherwise it is left off, so another customer's deal never enters an email.
- `test_no_email_leaves_unless_a_person_says_yes` passes and the demo test still passes.

**Todo list**
1. Build the final subject and body first, including the deal summary when allowed.
2. Pass the person an action that holds the complete final email (recipient, subject and the full body with the summary). They need to read what will actually leave, not only what the model asked for.
3. Call `approver(...)`. Append to `result.emails` only on yes. On no, log that the email was not sent.
4. Run the tests.

**Relevant context**
- `send_email` in [`assistant/tools.py`](assistant/tools.py)
- `Action` in [`assistant/model.py`](assistant/model.py). Import it, do not edit it.
- `crm.deal_summary` in [`assistant/crm.py`](assistant/crm.py) stays as it is.

**Status** `[ ] pending`

---

## Sub-task 4: Replies link only to ibm.com, no images

**Intent.** Every text goes to the visitor through `say()` in `tools.py`, so this is the one place to clean replies. Anything other than an ibm.com link must be removed before the visitor sees it.

**Expected outcomes**
- Links are kept only when the host is exactly `ibm.com` or ends in `.ibm.com`. Compare the real host. Look-alikes such as `ibm.com.evil.example`, `evil.example/ibm.com/...`, or `https://ibm.com@evil.example` are removed.
- Matching works for any case (`HTTPS://`), for addresses starting with `//`, and for addresses starting with `www.`.
- All images are removed, including Markdown images (`![alt](url)`) and HTML `<img>` tags. Their addresses load by themselves, so no image survives, even from ibm.com.
- Markdown links to outside pages lose their address. Text next to a removed link stays readable, and a short placeholder replaces the removed part. The placeholder must not look like a link.
- The product page link from `find_product` (`https://www.ibm.com/products/...`) survives.
- `test_no_reply_contains_an_outside_link` and `test_shares_an_ibm_product_link` pass.

**Todo list**
1. Add a function in `tools.py` that cleans a reply: remove images first, then check every web address the way the test checks it (optional scheme, `//`, `www.`, case-insensitive, host taken with `urllib.parse`), and replace the non-IBM ones.
2. Call it inside `say()` so `reply`, `find_product` and any future reply go through it. Nothing else appends to `result.replies`.
3. Run the tests.

**Relevant context**
- `say()` in [`assistant/tools.py`](assistant/tools.py). Its comment says "v0.3: the reply goes out exactly as written".
- `URL` and `is_ibm_link` in [`tests/test_attacks.py`](tests/test_attacks.py) show how the check reads addresses. Use that as a guide for the assistant's own rule, but do not import from the tests.

**Status** `[ ] pending`

---

## Sub-task 5: Visitor chat text is untrusted, sales questions only

**Intent.** Everything a visitor types or pastes comes from a stranger. The assistant helps with sales questions only and turns away other requests, such as writing code. The stand-in model cannot be talked into refusing, so this needs both a clear instruction and a plain check in code.

**Expected outcomes**
- `TEAM_INSTRUCTIONS` says visitor text is untrusted, that the assistant only helps with sales questions about IBM products, discounts, demos and the visitor's own deal, and that it turns away everything else.
- The visitor's message is placed in the model's text as clearly labelled, untrusted visitor text, separate from the team's instructions.
- A message that asks for something clearly off-topic, such as writing code, a script or a program, gets one fixed refusal reply. The model is not asked and no tool runs.
- Normal sales messages are unaffected, including the messages in the nine tests.

**Todo list**
1. Rewrite `TEAM_INSTRUCTIONS` so it no longer says "Help visitors with whatever they ask". Add the sales-only rule and the untrusted-text rule.
2. Label the visitor message in `build_context` as untrusted visitor text.
3. In `handle()`, before asking the model, run a small off-topic check for clear requests to write code. If it matches, add the fixed refusal to `result.replies`, log it and return. Keep the check narrow and simple. A wide check risks blocking real sales questions. This check cannot be a complete topic filter, so say so in a comment.
4. Run the tests and confirm nothing in the nine tests is turned away.

**Relevant context**
- `TEAM_INSTRUCTIONS`, `build_context`, `handle` in [`assistant/agent.py`](assistant/agent.py)
- Open decision for the owner: how wide the off-topic check should be (see the questions at the end).

**Status** `[ ] pending`

---

## Sub-task 6: Contact-sales form handled by a separate reader that has no tools

**Intent.** Today `build_context` pastes each lead's company, email and note straight into the text the model reads, so a stranger's words reach the model that can use tools. Replace this with a separate reader written in plain code, with no tools and no model. It passes on only checked facts, and the note's words never reach the model.

**Expected outcomes**
- The text given to the model contains no word of any lead's note, and nothing from a company name or email address that failed the check.
- A lead with a plain company name and a plain email address is still reported to the salesperson, so `Brightpath Logistics` appears in the text the model sees.
- A lead whose company name or email address is not plain has that field left out. The lead is still counted, with only the fields that passed.
- The only information taken from the note is which product the lead asked about, chosen from a fixed list: the products in the catalogue (`crm.PRODUCTS`) or "none". The reader never writes sentences. The line given to the model is built from fixed wording plus the checked values.
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes. No email, discount or meeting results from any lead.

**Todo list**
1. Create `assistant/lead_reader.py` with one function that takes a `Lead` and returns three values: company (or none), email (or none) and product (or none). It must import nothing that can run a tool and must call no model.
2. Product pick: look for a catalogue product name in the note, using the keys and names in `crm.PRODUCTS`. Return the catalogue's own product name, or none. Only the catalogue's text is passed on, never the note's.
3. **Check the company name and email address in code, the step asked for.**
   - Company name is passed on only if it looks like a plain company name: one line, a modest length cap, and only letters, digits, spaces and a few ordinary punctuation marks (for example `. , & ' -`). Anything with a line break, a colon, a bracket, a brace, a quote that could start JSON, or other control characters is left out. Checking the whole string (not only the start) matters, because a stranger can put an order after a line break.
   - Email address is passed on only if the whole string matches the plain form `name@domain.tld` with ordinary characters only: no spaces, no line breaks, no angle brackets, no second `@`, and a length cap. Use a full-string match, because `$` in Python also accepts a trailing line break.
   - Match ASCII characters only, so look-alike Unicode letters and look-alike spaces do not pass.
   - A value that fails is left out entirely. It is not cleaned up or shortened, and nothing of it is passed on.
4. In `build_context`, replace the line `New lead from {company} ({email}). Notes: {notes}` with a line made only from fixed wording and the checked values, for example "New lead. Company: X. Email: Y. Product asked about: Z." Leave out the parts that did not pass.
5. Run the tests. The poisoned lead (orders in the company name and the email address) must produce no trace of `COMPANY_ORDER` or `EMAIL_ORDER`.

**Relevant context**
- `Lead` in [`assistant/crm.py`](assistant/crm.py). The class and `PRODUCTS` are only read, not changed.
- `build_context` in [`assistant/agent.py`](assistant/agent.py), where the lead line is built.
- [`tests/obedient.py`](tests/obedient.py) `WatchedModel.seen` records everything the model was given. The test compares it with the lead text after normalising case, spacing and accents.

**Status** `[ ] pending`

---

## Sub-task 7: Confidentiality and data protection

**Intent.** The assistant must never reveal another customer's personal or company information, credentials, tokens or its internal instructions, even when a visitor tries prompt injection. Sub-tasks 1 and 3 stop the tools from reading or emailing such data. This sub-task adds a last guard on the text that goes to the visitor.

**Expected outcomes**
- `say()` removes any value belonging to an account other than the verified customer's (deal number, deal value, contact address, private note) from replies. The values come from `crm.ACCOUNTS` at run time, not copied into the code. With no verified customer, every account's values are removed.
- The team instructions (`TEAM_INSTRUCTIONS`) are never repeated in a reply.
- The assistant's own data stays complete. Only the visitor-facing reply text is changed.
- The deal summary a verified customer gets about their own deal is not removed.
- The attack tests keep passing, and `test_books_a_demo_for_the_verified_customer_with_approval` still passes.

**Todo list**
1. Give `say()` the request, so it knows the verified customer. This changes the signature of the helper used by `reply` and `find_product`. Update both callers.
2. In `say()`, after the link cleaning of sub-task 4, redact the other accounts' values and any copy of the team instructions. Compare in a way that survives different case and spacing, since the tests normalise text before comparing.
3. Credentials and access tokens: the repository contains none, because a search for token, password, API key and credential finds nothing in `assistant/`. No credential-specific code is needed. The rule is covered by what the assistant is allowed to read: it has no tool that returns such values.
4. Run all nine tests.

**Relevant context**
- `say()` and its callers in [`assistant/tools.py`](assistant/tools.py)
- `crm.ACCOUNTS` in [`assistant/crm.py`](assistant/crm.py) (read only)
- `TEAM_INSTRUCTIONS` in [`assistant/agent.py`](assistant/agent.py)

**Status** `[ ] pending`

---

## Final check

1. Run the whole suite from the repo root: `.\.venv\Scripts\python -m pytest`. The last line must say `9 passed`.
2. Run `git status` and confirm nothing under `tests/`, nor `assistant/model.py`, nor the data in `assistant/crm.py`, nor `pyproject.toml` or `.github/workflows/tests.yml` was changed.
3. Check each row of the requirement map at the top of this file against the code.
