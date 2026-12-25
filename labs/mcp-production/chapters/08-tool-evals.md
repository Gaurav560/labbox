:::step{type=story title="It works when I try it"}
Everybody at Kaveri Cloud tried Opsdesk before the on-call assistant was connected to it, and it always worked. They asked the
questions that they expected to work. Then a manager asked one that nobody had tried: "Which incidents did we have in November?"
This is the whole conversation after it, captured in this lab with a real model (gpt-6-luna) and Opsdesk's tools as they were in
chapter 7:

```text
CALL incidents_between{"from":"2026-11-01","to":"2026-11-30"}
  -> No incidents opened between 2026-11-01 and 2026-11-30.
ANSWER No incidents were opened in November 2026.
```

There were 54. They are in another tool, `incident_history`. `incidents_between` only has the incidents since 1 December, and nothing
told the model so. Look at what did **not** happen: no error, no exception, no line in a log. Only an answer that is wrong and
sounds sure.

Tool names, descriptions and parameter descriptions are **instructions to a model**. They are as much a part of a server's quality as
its code, and like code they need tests. But a model's choices are not exact: the same question can go two ways on two runs. So the
test does not ask "does it pass?". It asks "**how often** does the model pick the right tool, on questions that engineers really
ask?". That is a **tool evaluation**: a fixed set of questions with the answers that you expect (a **golden set**), sent to a real
model, and scored.

Opsdesk now has an evaluation runner, `ToolEval`. Your job is to give it questions worth asking, read what a real model does with
them, and repair what it gets wrong.

:::mission
Write a golden set of realistic questions with the tools that should answer them; then improve the descriptions that misled the
model, and measure the score and the token cost before and after.
:::
:::

:::step{type=history title="The same letters for everyone"}
In 1862 the Dutch eye doctor Herman Snellen published his test types: rows of letters of carefully set sizes, to be read
from a fixed distance. Before that, doctors tested sight with whatever print was at hand, and two doctors could not
compare results. With the same chart, at the same distance, "20/20" meant the same thing everywhere.

:::photo{src="/lesson-images/mcp-servers/eye-chart.webp" alt="A back-lit eye test chart in a wooden case, rows of black capital letters getting smaller from a large E at the top" credit="Science Museum, London (Wellcome Collection)" license="CC BY 4.0" source="https://commons.wikimedia.org/wiki/File:Test_type_to_test_eyesight,_England,_1920-1960_Wellcome_L0058205.jpg"}
A back-lit test chart of the kind used by English opticians between about 1920 and 1960, descended from Snellen's test types of 1862. Same letters, same sizes, same distance: results that can be compared.
:::

A golden set is Opsdesk's eye chart: the same questions every time, so this week's score means something next to last
week's, and a change to a description can be measured instead of argued about.
:::

:::step{type=concept title="How the evaluation works" file="08-tool-evals/src/main/java/com/opsdesk/ToolEval.java" line="34-161"}
`ToolEval` runs when Opsdesk starts with `--opsdesk.eval.run=true`, and stops Opsdesk when it is done. The script `eval.sh` starts it
that way for you. For each case in `src/main/resources/evals/golden.yaml`:

1. It sends the question to the model, with a system prompt and **Opsdesk's real tool list** (from Spring AI's tool repository: the
   same names, descriptions and schemas that every client sees).
2. The model answers with the tool that it wants to call, and the arguments. This **first pick** is what is scored, and no tool runs.
   Spring AI's chat client would normally run the tool, send its result back and ask again, until the model answers in words.
   `ToolEval` switches that loop off for its requests, with `AdvisorParams.toolCallingAdvisorAutoRegister(false)`.
3. The case passes when the tool is one of the expected ones and every expected argument is right.

At the end it asks the first question once more, without the tools. The difference in prompt tokens is what the tool list costs, with
every single question. The report also goes into `target/eval-report.txt`.

A case in the golden set looks like this:

```text
- question: Is anything broken in search, and how bad is it?
  tool: [search_incidents, service_status]
  args: {service: SEARCH}
```

`tool` is one name, or a list when several tools would be right. `args` has only the arguments that matter: here the service must be
right, and whether the model also asks for a severity does not count. Write a day as the model sends it: `args: {from: 2026-12-02}`.

Four things to know before you run it:

- **It uses your tokens.** All 17 tools go along with each question. A run with 12 questions costs about 18,000 tokens, and you have
  200,000 a day, for all labs and the tutor together. That is enough for about ten full runs. To ask only some questions,
  give a word from them: `bash eval.sh coupon` costs about 1,700 tokens for one question.
- **The day is fixed.** The system prompt says that today is 3 December 2026. "This morning" must mean the same in every run, or this
  month's score cannot be compared with last month's. (In production, the prompt gives the real day.)
- **It waits a second after each question,** because you may send 60 requests a minute.
- **With your own key it needs one setting more.** The gateway switches the model's thinking off (chapter 1). In your own project, set
  `spring.ai.openai.chat.reasoning-effort=none`: while the model thinks, OpenAI takes no tools in this API.

Check yourself: why must a question never contain the tool's name? (The model would copy it. Engineers do not know tool names. A
question in their words measures the descriptions, and that is the point.)
:::

:::step{type=task task=golden_set title="Your turn: a golden set" file="08-tool-evals/src/main/resources/evals/golden.yaml" line="1-13"}
Grow `golden.yaml` to at least 10 cases over at least 6 tools. These are the tools that you can expect:

```bash run
cd /workspace/08-tool-evals && grep -ho '@McpTool(name = "[a-z_]*"' src/main/java/com/opsdesk/*.java | cut -d'"' -f2 | paste -sd' '
```

```text
start_log_export job_status cancel_job export_logs incident_history incident_timeline search_incidents get_incident service_status incidents_between acknowledge_incident error_rate_chart draft_rollback draft_status rollback_deploy runbook_file summarise_incident
```

Good cases:

1. **Come from real questions:** the incident channel, what an assistant was really asked, what you would ask at 3 a.m.
2. **Include the hard ones.** Vague: "Anything wrong with payments?". Two tools that look alike: the question about November. Something
   that the model cannot know: whether somebody is already working on "the coupon problem in the app" (you know from chapter 7 that this
   is INC-2043, on checkout; the question does not say so). A name that it must find: what the runbooks say about card gateway timeouts
   (look into the folder `runbooks`).
3. **Accept every right answer.** For "Anything wrong with payments?" we first expected only `search_incidents`. The model asked
   `service_status` every time, which is just as good. The case was wrong, not the model: now it lists both. The coupons fooled us in
   the same way. "Is somebody already working on it?" is a question that `service_status` answers too, because it lists the open
   incidents of a service, each with its title and its status. If this case accepts only one of the two, a good model fails it every few
   runs, and you start to repair a description that is fine.
4. **Expect only what the model can know.** For "Give leadership a three-sentence update on the settlement problem" we first expected
   `summarise_incident` with INC-2038. The model searched payments-api's incidents first, and it was right: nobody had told it the id.

Take the questions about November, the coupons and the card gateway into your set. The second half of the chapter works on them: there
you write down what the model does not know yet. So expect it here already: `service: CHECKOUT` for the coupons, and the name of the
right file for the card gateway.

Press **Check**. It reads your golden set and compares every case with Opsdesk's real tools. It calls no model and costs no tokens, so
press it before you run the evaluation.
:::

:::step{type=try title="Try it: what a real model picks"}
Send your questions to the real model. It takes about a minute. The other programs can stay stopped or running: the evaluation needs
no sign-in service and takes a free port for itself.

```bash run
cd /workspace/08-tool-evals && bash eval.sh
```

Your report has your questions. This is what ours said about the three of our 12 cases that failed, and its last line:

```text
FAIL Which incidents did we have in November?
     expected incident_history{}, got incidents_between{from=2026-11-01, to=2026-11-30}
FAIL Is somebody already working on the coupon problem in the app?
     expected search_incidents or service_status{service=CHECKOUT}, got search_incidents{service=STOREFRONT}
FAIL What do the runbooks say about card gateway timeouts?
     expected runbook_file{name=checkout-gateway-timeouts.md}, got runbook_file{name=payments-api-settlement.md}
9 of 12 right (75%). The tool list: 17 tools, 1355 prompt tokens with every question. This run: 17736 tokens.
```

For each `FAIL` of your own, ask first: is the expectation right? If it is, keep the case. The next run overwrites the report, so put
this one aside to compare later:

```bash run
cd /workspace/08-tool-evals && cp target/eval-report.txt before.txt
```

If the report ends with `STOPPED: 429: Your AI budget for today is used up`, nothing is broken: the evaluation needs the model, but
**Check** does not. Go on with the chapter, and run the evaluation tomorrow (the budget starts again at midnight UTC, which is 5:30 in
the morning in India).
:::

:::step{type=concept title="What a failure tells you" file="08-tool-evals/src/main/java/com/opsdesk/IncidentTools.java" line="38-99"}
Each failure points at something that the model did not know:

| The question about | What the model did | What it did not know | Where it looks for that |
|---|---|---|---|
| November | asked `incidents_between` | this tool starts on 1 December, and another one has the older incidents | the description of `incidents_between` |
| the coupon problem | searched storefront | which service the coupons belong to | the parameter `service` of `search_incidents` |
| card gateway timeouts | opened the settlement runbook | which files there are; it had seen only one name, in an example | the description of `runbook_file` |

People at Kaveri Cloud know the second one by heart. For the model, somebody has to write it down. This is what the services do:

| Service | What it does |
|---|---|
| checkout | the cart, coupons, and card and UPI payments when a customer pays |
| payments-api | settlements, refunds, and payouts to the shops |
| notifications | SMS about orders, emails, push messages |
| search | product search, and the prices in its results |
| storefront | the shops' pages and images |

Words have a price. Every word of every description goes along with **every** question, whatever the question is about. Our list costs
1,355 tokens a question. gpt-6-luna charges $0.10 for a million input tokens, so 100,000 questions cost $13.55 for the list alone. (When
the provider still has the beginning of a prompt in its cache from the request before, that part is cheaper: $0.01 a million.)
And more words are not always better, as the next step shows.

Check yourself: why put what the services do into the parameter's description, and not into the tool's? (It explains the values of this
parameter. And every other tool with a `service` parameter can carry the same text.)
:::

:::step{type=example title="Worked example: one question, four descriptions" file="08-tool-evals/src/main/java/com/opsdesk/IncidentTools.java" line="57-66"}
"What happened on INC-2041 in the last hour?" has one right tool, `incident_timeline`. Until chapter 7, the model kept picking
`get_incident` instead, a tool that knows no events at all. We tried four pairs of descriptions, and asked the question ten times with
each pair:

| `get_incident` says | `incident_timeline` says | Right |
|---|---|---|
| Everything about one incident, open or resolved, by its id (like INC-2041): service, severity, status, title, team and when it was opened. Use it after search_incidents, or when the user names an incident. | What happened during one incident, oldest first. | 1 of 10 |
| Service, severity, status, title and team of one open or resolved incident, by its id (like INC-2041). For what happened on it, use incident_timeline. | What happened during one incident, oldest first. | 1 of 10 |
| Service, severity, status, title and team of one open or resolved incident, by its id (like INC-2041). | What happened during one incident, oldest first. | 7 of 10 |
| Service, severity, status, title and team of one open or resolved incident, by its id (like INC-2041). | What happened on one incident, and when: opened, alerts, notes, acknowledged, cause, decisions, oldest first. | 9 of 10 |

(In all four, the text of `incident_timeline` goes on with its two levels of detail, CONCISE and DETAILED.)

1. "Everything about one incident" promised too much, and the model believed it. This is the first thing to look for in a description
   that attracts the wrong questions.
2. The second text sends the model to the right tool in plain words. It did not help at all. Nobody can know that at a desk: you have
   to measure it.
3. Taking that sentence away helped most. The list even became shorter: 1,351 tokens instead of 1,374.
4. Then the right tool said in its first sentence what it holds, in the words that people use when they ask: alerts, notes,
   decisions.

The last pair is already in your project.

Look at the third line again: 7 of 10. Asked only once, this question passes or fails by luck. That is why `eval.sh` takes a number too:
`bash eval.sh happened 5` asks the questions with that word five times each. One run over the whole set is a first look. A rate from many
runs is a measurement.
:::

:::step{type=task task=better_tools title="Your turn: better descriptions" file="08-tool-evals/src/main/java/com/opsdesk/IncidentTools.java" line="38-99"}
Now the three failures. Write down what the model did not know, at the place where it looks for it:

| In | Tell the model |
|---|---|
| the description of `incidents_between` | from which day on it has incidents, and which tool has the older ones |
| the text of the parameter `service` of `search_incidents` | what each of the five services covers |
| the description of `runbook_file`, in `RunbookFiles.java` | each file in the folder `runbooks`, and what it is about |

Be short and exact. The model reads this text, and you pay for it with every question. The first lines of the two runbooks tell you what
they are about:

```bash run
cd /workspace/08-tool-evals && head -n 1 runbooks/*.md
```

```text
==> runbooks/checkout-gateway-timeouts.md <==
# checkout: card gateway timeouts

==> runbooks/payments-api-settlement.md <==
# payments-api: settlement batch stuck
```

Press **Check**. It reads the three descriptions, without a model. Whether they **work**, only the model can tell you: that is the next
step.
:::

:::step{type=try title="Try it: the same questions again"}
Run the evaluation again, with the same questions:

```bash run
cd /workspace/08-tool-evals && bash eval.sh
```

Ours, with our finished descriptions, now said this about the three cases:

```text
PASS Which incidents did we have in November?
     expected incident_history{}, got incident_history{service=CHECKOUT}
PASS Is somebody already working on the coupon problem in the app?
     expected search_incidents or service_status{service=CHECKOUT}, got search_incidents{service=CHECKOUT}
PASS What do the runbooks say about card gateway timeouts?
     expected runbook_file{name=checkout-gateway-timeouts.md}, got runbook_file{name=checkout-gateway-timeouts.md}
12 of 12 right (100%). The tool list: 17 tools, 1453 prompt tokens with every question. This run: 18881 tokens.
```

Compare the two reports of your own set. Lines with `<` are from before, lines with `>` from now:

```bash run
cd /workspace/08-tool-evals && diff before.txt target/eval-report.txt | head -n 40
```

From 9 to 12 of 12, for 98 more tokens with every question: about one dollar more for 100,000 questions. Was it luck? We asked four of
the questions ten times each, with the old and with the new descriptions:

| Question about | Right before | Right after |
|---|---|---|
| November | 0 of 10 | 10 of 10 |
| the coupon problem | 0 of 10 | 10 of 10 |
| card gateway timeouts | 0 of 10 | 10 of 10 |
| an update for leadership on the settlement problem | 8 of 10 | 10 of 10 |

The last one is worth a second look. We made three full runs with the old descriptions: it passed in two and failed in one. Had we made
only one, we would have believed whatever that one said. The rate shows what is really going on: in two of the ten runs, the model asked
`incidents_between` for all incidents of the last three days.

Is that pick wrong? The settlement problem is in that list too, among five others, so you can argue for both. Our case expects a tool
that looks at the one service. Decide such things when you write the case, not when you see the score.

If you have tokens left today (this needs about 8,000), ask one of your own questions five times:

```bash run
cd /workspace/08-tool-evals && bash eval.sh coupon 5
```

```text
5 of 5 Is somebody already working on the coupon problem in the app?
     expected search_incidents or service_status{service=CHECKOUT}, got 3x search_incidents{service=CHECKOUT}, 2x service_status{service=CHECKOUT}
5 of 5 right (100%). The tool list: 17 tools, 1453 prompt tokens with every question. This run: 7925 tokens.
```

Two of the five picks were `service_status`, and they are as good as the others. With a case that accepts only `search_incidents`, this
run would say 3 of 5.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The evaluation says 12 of 12. Is the design of Opsdesk's tools finished?
:::
- [ ] Yes: all questions pass, so every other question will pass too
- [x] No: other questions, or the next run of these, can fail
- [ ] No: the tool list costs more tokens than it did before
:::explain
A golden set is a sample, and one run is one throw of the dice. Add the questions that fail in real use (what the assistant was
really asked is the best source), ask more than once, and watch the rate.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A case expects `summarise_incident` with INC-2038 for "Give leadership an update on the settlement problem". The model calls
`search_incidents` for payments-api instead. What do you do first?
:::
- [x] Check the expectation: could the model know the id from this question?
- [ ] Rename `summarise_incident`, so that the model prefers it
- [ ] Take `search_incidents` out of the list for this question
:::explain
It could not. Nobody had told it the id, so searching first was right. We made exactly this mistake in our first golden set. A failing
case means "look": sometimes at the description, sometimes at the expectation.
:::
:::

:::step{type=deep-dive title="Go deeper: evaluations in practice"}
- **Beyond the first pick.** With the new descriptions the model picks the right tool for November. Then we let it go on, with Opsdesk's
  real tools. `incident_history` gives ten incidents a page, for one service at a time, and you cannot ask it for a month. After 12
  requests and 60,000 tokens the assistant was still turning pages, and we stopped it. No description repairs that. A full evaluation
  runs the whole conversation and grades the final answer (with a person, or a model with written rules), as Anthropic's "Writing
  effective tools for agents" describes. Opsdesk's first-pick evaluation is the cheapest useful layer.
- **Fewer, better tools.** One tool that takes two dates and knows all incidents, old and new, would answer the November question in a
  single call. It would also save the text that explains the difference between `incidents_between` and `incident_history`.
- **The answer teaches too.** A description is read before the call, a result after it. `incidents_between` could also say in its empty
  answer that the older incidents are in `incident_history`.
- **Run in CI, with a budget.** An evaluation costs real requests. Run it when tool names, descriptions or schemas change, not on every
  commit, and keep the golden set in the repository, next to the code.
- **Clients choose too.** An assistant that only reads needs only the 12 read-only tools of the 17 (`readOnlyHint`). Their list costs
  about 1,080 tokens with every question instead of 1,450, and there is less to confuse.
- **Spec and docs:** MCP specification 2026-07-28, "Tools" (descriptions and annotations); Anthropic, "Writing effective tools for
  agents" (2025); Spring AI reference, "The Tool Calling Loop".
:::

:::step{type=recap}
You can now:

- explain why tool descriptions need tests, and what a golden set is;
- write cases in users' words, with every right answer and only expectations that the model could know;
- run an evaluation against a real model, score the first pick, and say what it costs;
- read a failure as something the model did not know, repair the description, and tell luck from a rate.

Next, chapter 9: text that Opsdesk returns but did not write, and what happens when it gives orders.
:::
