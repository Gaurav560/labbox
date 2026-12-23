:::step{type=story title="What the adjusters say, and what the inbox says"}
You now know that a claim takes 12.5 days. Your next question is: **where do those days go?**

You spend Tuesday morning with the adjusters. Everyone has an answer. Sunil says the policy system is slow. Farah says
garages send estimates late. Meera says customers keep asking for status updates. All three are probably true. None of
them tells you which problem to solve first.

So you ask for something else: a sample of real work. The team lead exports 40 emails from the claims inbox, and next
to each one an adjuster writes down roughly how many minutes it took to deal with. It is in your project as
`data/inbox_sample.csv`.

This is **discovery**: finding out how the work is really done, from the work itself, before deciding what to build.
In this chapter you sort those 40 emails and find what costs the most time. The answer is not the one anyone said.

:::mission
Sort a sample of the customer's real work into kinds, then find the kind that costs the most time, not the one that
shows up the most.
:::
:::

:::step{type=concept title="Discovery: go and see the work"}
An FDE's first weeks are mostly listening and looking. **Discovery** has three sources, and you need all three:

| Source | What it gives you | Its weakness |
|---|---|---|
| Interviews | people's goals, pains and words | memory is selective; people describe the work as it should be |
| Watching the work | the real steps, the workarounds, the copy-pasting | slow, and you see only a few cases |
| The data | how often each thing happens, and how long it takes | it says what, never why |

The interviews told you three stories. The data will tell you how big each story is. Together they tell you where to
start.

Discovery is not only for the start. Every time something surprising happens later (a demo goes badly, a number moves),
you go back to the work and look again.

Check yourself: if three adjusters each name a different biggest problem, what settles it? The work itself: counting
what really happens, with the time it takes.
:::

:::step{type=concept title="Five questions that get real answers"}
"What is your biggest problem?" is a weak question. It asks for an opinion, and people answer with whatever annoyed them
this morning. Ask about **the last time**, and ask for the steps. These five work in almost any office:

| Ask | Why it works |
|---|---|
| "Take the last claim you closed. What did you do first? And then?" | you hear the real steps, not the official ones |
| "Where did you have to stop and wait, and for whom?" | waiting is where the days go, and nobody counts it |
| "What did you have to ask the customer twice?" | shows the work that is done again |
| "What do you keep outside the system: a list, a notebook, a chat group?" | shows what the system cannot do |
| "What must never go wrong?" | gives you the rules nobody wrote down |

Then be quiet and write down their words.

Here is what one good question does. In the morning Sunil said that the policy system is slow. After lunch you ask him about
the last claim he closed, and he says: "The email came on Monday. On Wednesday I opened the photos, and the number plate
was not on any of them. I wrote back. New ones came on Saturday, and one was blurred, so I wrote again."

The policy system is not in that story at all. Photos are in it three times. One story proves nothing yet, but it tells you
what to count: how much of the team's time goes on photos? That is the reason you ask for the sample of 40 emails, with the
minutes beside each one.
:::

:::step{type=history title="Go and see, and the vital few"}
:::before{title="Before: deciding from the office"}
In factories of the early twentieth century, improvements were usually designed by managers and engineers away from
the floor, from reports. Problems that were obvious to workers often never reached the people deciding what to change.
:::

Two ideas from manufacturing are the roots of good discovery.

**Go and see.** At Toyota, the engineer Taiichi Ohno built the Toyota Production System in the decades after the Second
World War. One of its rules is known as **genchi genbutsu**, roughly "the real place, the real thing": to understand a
problem, go to where the work happens and look at it yourself, instead of reading a report about it.

This is Taiichi Ohno, the Toyota engineer behind that rule. He was known for drawing a chalk circle on the factory floor
and asking a manager to stand in it for hours, just watching the work, until they saw the problem for themselves. An
FDE sitting with the adjusters is standing in Ohno's circle.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-ohno.webp" alt="A black and white portrait of a man with short dark hair and a small moustache, in a suit and tie." credit="Toyota Motor Co., company history editorial committee" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Ohno-Taiichi-1.jpg"}
Taiichi Ohno (1912 to 1990), who built the Toyota Production System.
:::

**The vital few.** In 1896 the Italian economist Vilfredo Pareto observed that a small share of the people in Italy
owned a large share of the land. Decades later, the quality engineer Joseph Juran noticed the same shape in defects: a
few causes produced most of the problems. He called them "the vital few and the trivial many", and named the idea after
Pareto. Today it is called the **Pareto principle**, often stated as "80% of the effects come from 20% of the causes"
(the exact numbers vary; the shape is what matters).

:::solved
Look at the real work, count the causes, and fix the few that matter most first.
:::

:::timeline
- **1896** Pareto describes the uneven spread of land ownership in Italy.
- **1950s** Toyota develops the production system that includes "go and see".
- **1951** Juran's Quality Control Handbook spreads "the vital few and the trivial many" in quality management.
:::

:::funfact
In 1975 Juran published an article called "The Non-Pareto Principle; Mea Culpa", admitting that Pareto had only
studied wealth, and that the general principle was Juran's own idea with Pareto's name on it. The name stuck anyway.
:::
:::

:::step{type=concept title="Sorting emails with rules" file="02-discovery/discovery.py" line="14-20"}
To count kinds of work, each email needs a **kind**. You and the team agreed five kinds after reading the sample:

| Kind | What the email is about |
|---|---|
| `photos` | a photo was asked for, sent, resent or argued about |
| `status` | "where is my claim?" |
| `new_claim` | a new accident, theft or damage |
| `documents` | the RC book (the vehicle's registration certificate), the driving licence, an invoice, an estimate, the PAN card (India's income tax number) |
| `complaint` | an escalation or an unhappy customer |

Anything else is `other`.

You could ask a model to sort them. Not yet. For 40 emails, a few **keyword rules** are faster to write, free to run,
and easy to explain to Meera. If simple rules give a clear answer, you have learned something cheaply. If they do not,
you have learned where the hard part is.

A rule here is a test like "does the text contain the word `photo`?". Two details decide whether rules work:

1. **Look everywhere, in one case.** Join the subject and the body, and lower-case the result once, so "PHOTO", "Photo"
   and "photo" all match.
2. **Order matters.** A photo email often also says "attached". If the documents rule ran first, it would grab the photo
   email. So the rules run in a fixed order, and the first match wins.
:::

:::step{type=example title="Worked example: first match wins"}
This is only to read; it is not in your project. A tiny classifier for a garage's messages:

```python
def kind(message):
    text = message.lower()
    if "brake" in text:
        return "brakes"
    if "tyre" in text or "puncture" in text:
        return "tyres"
    return "other"

print(kind("Brake noise and a PUNCTURE"))  # brakes
print(kind("Puncture near Swargate"))      # tyres
print(kind("Car wash please"))             # other
```

- `message.lower()` happens once, at the top; every test then compares lower-case words.
- `"brake" in text` asks whether that word appears anywhere in the text.
- The first message mentions both brakes and a puncture. Brakes come first in the code, so it is `brakes`. Put the
  most important or most specific kinds first.
- Each `return` ends the function, so later rules never run once one has matched.
:::

:::step{type=predict title="Guess first"}
:::question
The rules look for `"rc"` to find documents (for the RC book). The email "New claim: auto rickshaw ... Commercial policy
DS-POL-90021" has the letters "rc" inside the word "Commercial". Which kind does it get?
:::
- [x] `new_claim`: that rule runs before the documents rule
- [ ] `documents`: the letters "rc" are in the text
- [ ] `other`: two rules match, so neither decides
:::explain
`"rc" in text` matches inside "commercial", so on its own the documents rule would be wrong. The order saves it: "new
claim" is tested first and wins. Short keywords match inside other words; keep them late in the order, or match them
with spaces around them.
:::
:::

:::step{type=try title="The inbox, unsorted"}
Run the report before writing the rules:

```bash run
cd /workspace/02-discovery && python discovery.py
```

```text
kind        emails  minutes
photos           0        0
status           0        0
new_claim        0        0
documents        0        0
complaint        0        0
other           40      464
costliest: ('', 0.0)
```

All 40 emails are `other`, and together they took **464 minutes**: almost 8 hours of adjuster time for 40 emails. That
total is real; the sorting is what you add.
:::

:::step{type=task task=classify_email title="Your turn: sort the inbox by what each email is about"}
Write `classify(email)` in `discovery.py`. It takes one email (a dict with `subject` and `body`) and returns the name of its
kind. You and the team agreed on these words, in this order:

| Order | Kind | The email contains one of |
|---|---|---|
| 1 | `photos` | photo |
| 2 | `status` | status, update, where is |
| 3 | `new_claim` | new claim |
| 4 | `documents` | attach, rc, invoice, estimate, pan |
| 5 | `complaint` | complaint, escalat, unhappy, disappointed, poor service |
| | `other` | none of these |

These cases must work:

- `PHOTO`, `Photo` and `photo` all count.
- The word may stand in the subject or in the body. The email "Documents", with the body "Sending PAN and cancelled cheque",
  is a `documents` email only because of its body.
- "Photos for claim DS-26-10014 ... attached" is `photos`: the first kind that matches wins.

Try your function on one email:

```bash run
cd /workspace/02-discovery && python -c "from discovery import classify; print(classify({'subject': 'Documents', 'body': 'Sending PAN and cancelled cheque'}))"
```

```text
documents
```

Then run the report again. The pile of 40 `other` emails is now sorted:

```bash run
cd /workspace/02-discovery && python discovery.py
```

```text
kind        emails  minutes
photos          10      207
status          13       36
new_claim        7      136
documents        4       21
complaint        3       49
other            3       15
...
```

The last line still says `('', 0.0)`. That is the next task. Press **Check**.
:::

:::step{type=concept title="Count is not cost" file="02-discovery/discovery.py" line="32-36"}
With every email sorted, the obvious question is "which kind is most common?". It is the wrong question.

What Meera wants back is her team's **time**. A status email ("where is my claim?") takes an adjuster two or three
minutes: look it up, reply. A photo email can take twenty: open the attachment, compare it with what the surveyor
needed, find it is the wrong angle, write back explaining which photo, and wait. Five quick emails cost less than one
slow one.

So the question becomes: **which kind costs the most minutes?** `minutes_by_kind` (already written, lines 23 to 29) gives a
dict with the total minutes of each kind. You need the key with the largest value, and its share of the total.

Here is that idea on another dict, the seconds a web shop's visitors spend waiting. Only to read; it is not in your
project:

```python
seconds = {"login": 40, "search": 310, "payment": 95}

slowest = max(seconds, key=seconds.get)
total = sum(seconds.values())
print(slowest)                                      # search
print(round(seconds[slowest] / total * 100, 1))     # 69.7
```

- Looping over a dict gives its **keys**, so `max(seconds)` alone would compare the names and answer `"search"` only by luck
  of the alphabet.
- `key=seconds.get` tells `max` what to compare: for each key, the value that belongs to it. It still returns the key.
- The share is one value divided by the sum of all values, times 100.

A share is easier to say in a meeting than a raw number: "this one kind is almost half of the inbox work".
:::

:::step{type=task task=costliest_kind title="Your turn: find what eats the adjusters' time"}
Write `costliest(emails)`. It returns a pair: the kind that costs the adjusters the most **minutes**, and its share of all
the minutes in percent, rounded to 1 decimal place.

| Emails | `costliest` gives |
|---|---|
| the 40 in the sample | `("photos", 44.6)` |
| two status emails of 2 minutes each, one photo email of 10 minutes | `("photos", 71.4)` |

In the second row there are more status emails than photo emails, and photos still win. Try that row with your own code:

```bash run
cd /workspace/02-discovery && python -c "from discovery import costliest; status = {'subject': 'Status?', 'body': '', 'minutes': '2'}; photo = {'subject': 'Photo', 'body': '', 'minutes': '10'}; print(costliest([status, status, photo]))"
```

```text
('photos', 71.4)
```

Press **Check**.
:::

:::step{type=try title="The real shape of the inbox"}
```bash run
cd /workspace/02-discovery && python discovery.py
```

```text
kind        emails  minutes
photos          10      207
status          13       36
new_claim        7      136
documents        4       21
complaint        3       49
other            3       15
costliest: ('photos', 44.6)
```

Read it slowly, because this table changes the project:

- **Status** emails are the most common kind: 13 of the 40. Meera was right that customers keep asking. But each one takes
  about three minutes, so all of them together cost **36 minutes**.
- **Photos** are only 10 emails, and they cost **207 minutes: 44.6%** of all the time. Wrong photos, missing photos, photos
  that need explaining.
- **New claims** take long each (136 minutes for 7), but they are the real work of an insurer. You will help with them, not
  remove them.

If you had ranked by the number of emails, status would have won, and you would have built an automatic "where is my claim?"
reply that saves half an hour in every 40 emails. Ranking by minutes gives a different answer.

And look at the three `other` emails: "When will I get the money", "Which documents?", "Any news?". The last one is clearly
a status question that no keyword caught. Rules handle the phrasings someone thought of; real people write in many more.
Remember this when Part 3 brings in a model.

Now you can say something useful on Wednesday: "Status emails are the ones you see all day. Photos are the ones that cost
you: nearly half of the inbox time." What to build first is a separate question, because the largest pile is not always the
best place to start. Chapter 3 decides that.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Status emails are 13 of 40 and take 36 minutes. Photo emails are 10 of 40 and take 207 minutes. Which is the bigger problem
for the claims team?
:::
- [ ] Status: it is the most common kind, and customers ask about it every day
- [x] Photos: they cost by far the most time
- [ ] Both the same: together they are more than half of the emails
:::explain
Rank by cost, not by count. A cheap, frequent task may be worth automating later. The pile that eats nearly half of the time
is the bigger problem.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why sort the emails with keyword rules before trying a model?
:::
- [ ] Models cannot read emails as short as these
- [ ] Rules are always more accurate than a model, also for new phrasings
- [x] For 40 emails, rules are quick, free and easy to explain
:::explain
Rules are the cheap first instrument. Where they fail (like "Any news on my claim from last month?") is exactly where a
model may earn its cost, and now you have examples to test it on.
:::
:::

:::step{type=deep-dive title="Go deeper: discovery in real engagements"}
**Shadowing.** Sit next to an adjuster for half a day with their permission, and write down every step and every switch
between programs. The workarounds (a personal spreadsheet, a WhatsApp group with garages) are often where the real
process lives.

**Sample size.** 40 emails is enough to see a shape, not to quote a precise percentage to a board. Before the business
case, get a larger sample (a month of the inbox) and check that the shape holds.

**Write it down the same day.** FDEs keep a short discovery log: who said what, which numbers came from data and which
from memory, and open questions. It becomes the scope document of chapter 3 and the handover of chapter 21.

**The customer's words.** Note the words people use ("survey photos", "RC copy"). Your prompts, labels and screens will
read better in their language than in yours.
:::

:::step{type=recap}
You can now:

- run discovery from interviews, observation and data, and know what each one misses;
- sort a sample of real work with ordered keyword rules, and see where rules fall short;
- rank problems by the time they cost, not by how often they appear;
- tell the customer where the time goes, as a share they can repeat in a meeting.

Next, chapter 3: scoping. You know where the time goes. Now decide what the pilot does, for which claims, and what has to
wait, and write a goal that can be won or lost.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-02-notes.webp" alt="Handwritten notes about discovery: Discovery means looking at the real work. Interviews, watching and data each miss something. Sort the work into kinds, then count. Rank problems by time, not by count. Photo emails took 44.6% of the time. Rules miss the phrasings people really use." ai="true"}
One page of notes for this chapter.
:::
:::
