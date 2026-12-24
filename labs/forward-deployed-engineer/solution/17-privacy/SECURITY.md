# Claimdesk: the page for the security review

For Priya, claims IT, Deccan Shield. Five questions, and for each answer the proof.

What it is for: Claimdesk reads a claim email and drafts "pay" or "refer". An adjuster decides every claim. The model is
OpenAI's gpt-6-luna, reached through the company's gateway under the name ai-chat. This page covers the reading of claim emails
only. The question helper of chapter 11 sends whole policies to the model, with the holder's name, so it needs its own page.

## 1. Where does the data go?

The text of the claim email goes to the gateway, and from there to OpenAI. Nothing else goes: no photos, and nothing from the
policy database. Mobile numbers, email addresses and 12-digit IDs are replaced before the text leaves. Names, policy numbers and
registrations are not. By default, OpenAI keeps requests for up to 30 days, to look for abuse, and does not train on them (its
page on data controls, December 2026).

Proof: the only call is in `extract.py`, in `extract_claim`. It sends `redact(email_text)`.

## 2. Who can read it?

The full email stays in the mail system, under its access rules. The gateway's record of each request: the gateway's owners.
Claimdesk's log: the claims IT team, and no longer the whole operations team.

Proof: the rights of the log file on the server (`ls -l`).

## 3. What does the log keep, and for how long?

For each email: its id, its length, which fields were read, the problem if there was one, the flags, and the first 160
characters of the text, without the header and after the redaction. A name or a landline number inside the text can still be
there, and the policy number and the registration lead to a person. So the log is deleted after 30 days.

Proof: `python privacy.py`, the lines after "the log".

## 4. What can the model do?

Fill in six fields. It cannot pay, change a policy or write to a customer. Rules in code make the draft, and an adjuster
decides.

Proof: `RESPONSE_FORMAT` in `extract.py`, and the pilot limit in the rules (chapter 13).

## 5. How do we switch it off?

Set CLAIMDESK_OFF=1 and restart Claimdesk. No email leaves from then on. Every claim goes to an adjuster, as it did before
Claimdesk.

Proof: `CLAIMDESK_OFF=1 python inject.py`
