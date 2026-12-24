# Claimdesk: the page for the security review

For Priya, claims IT, Deccan Shield. Five questions, and for each answer the proof. The proofs in test_claimdesk.py run on every
change, so an answer that is no longer true turns the build red.

What it is for: Claimdesk reads a claim email and drafts "pay" or "refer". An adjuster decides every claim. The model is
OpenAI's gpt-6-luna, reached through the company's gateway under the name ai-chat.

## 1. Where does the data go?

The text of the claim email goes to the gateway, and from there to OpenAI. Nothing else goes: no photos, and nothing from the
policy database. Mobile numbers, email addresses and 12-digit IDs are replaced before the text leaves. Names, policy numbers and
registrations are not. By default, OpenAI keeps requests for up to 30 days, to look for abuse, and does not train on them (its
page on data controls, December 2026).

Proof: test_private_data_does_not_leave

## 2. Who can read it?

The full email stays in the mail system, under its access rules. The gateway's record of each request: the gateway's owners.
Claimdesk's log: the claims IT team. /triage itself asks nobody for a password, so only programs on Claimdesk's own server can
reach it. The program that fetches the emails from the mail system runs there too.

Proof: the port is published on 127.0.0.1 only (RUNBOOK.md), and the rights of the log on the server.

## 3. What does the log keep, and for how long?

For each email: its id, its length, which fields were read, the problem if there was one, the flags, the draft, the time and the
tokens, and the first 160 characters of the text, without the header and after the redaction. A name or a landline number inside
the text can still be there, and the policy number and the registration lead to a person. So the log is deleted after 30 days.

Proof: test_private_data_is_not_in_the_log

## 4. What can the model do?

Fill in six fields. It cannot pay, change a policy or write to a customer. Rules in code make the draft, and an adjuster
decides.

Proof: RESPONSE_FORMAT in extract.py, and test_each_rule_refers

## 5. How do we switch it off?

Set CLAIMDESK_OFF=1 and start Claimdesk again. No email leaves from then on. Every claim goes to an adjuster, as it did before
Claimdesk.

Proof: test_switched_off_sends_nothing
