# Decision 1: who decides a draft?

Status: accepted, for the pilot (two-wheelers, by email, up to Rs 50,000)

## Context

Every claim email needs a draft, pay or refer, with the reasons. The rules are agreed in writing. An adjuster decides every claim,
and works with the reasons. We built two designs and sent both the same 30 emails, three times each:

- A: the model reads six fields, code applies the rules (`/triage`).
- B: an agent gets the rules in words and the tool get_policy, and gives the draft and the reasons.

| | A | B |
|---|---|---|
| Right drafts, of 30 | 27, 27, 28 | 28, 29, 28 |
| With exactly the right reasons | 27, 27, 28 | 25, 25, 25 |
| Calls to the model for one claim | 1 | 2 |
| Rupees for 1,000 claims | 5 | 11 |

## Decision

We take A: the model reads, code decides. The adjusters work with the reasons, and B gave a wrong or an extra reason in 5 of 30
drafts, not always at the same claims. A was wrong at three claims, each time because one field was read wrongly. That can be
repaired and tested. The costs did not decide: both are tiny.

## Consequences

Good: every rule has a test that needs no model, and the same six fields always get the same draft. When the model behind ai-chat
changes, we only have to test the reading again, not the rules.

The price: a new rule needs a programmer. And code is strict: A sent two policy numbers in another form to an adjuster as "unknown
policy", which B understood in most runs.

We look at it again when an agent gives exactly the right reasons for all 30 claims in three runs, or when the
rules get too many to keep in code.
