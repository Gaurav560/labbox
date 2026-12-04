:::step{type=story title="It works when I try it"}
When the on-call assistant was first connected to Opsdesk, a real model answered "what should I check first for a stuck settlement batch?" by
asking a question back, instead of reading the runbook that was right there. Nobody had noticed, because everyone who
tried Opsdesk asked the questions they expected to work.

Tool names, descriptions and parameter descriptions are **instructions to a model**. They are as much a part of a
server's quality as its code, and like code they need tests. But a model's choices are not exact: the same question can
go two ways on two runs. So the test is not "does it pass?" but "**how often** does the model pick the right tool, on
questions engineers really ask?" That is a **tool evaluation**: a fixed set of questions with the answers you expect (a
**golden set**), run against a real model, scored.

Opsdesk now has an evaluation runner, `ToolEval`. Your job is to give it questions worth asking, read what a real model
does with them, and fix what it gets wrong.

:::mission
Write a golden set of realistic questions with the tools that should answer them; then improve the descriptions that
misled the model, and measure the score and the token cost before and after.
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

:::step{type=concept title="How the evaluation works" file="08-tool-evals/src/main/java/com/opsdesk/ToolEval.java" line="1-139"}
`ToolEval` runs when Opsdesk starts with `--opsdesk.eval.run=true`, then stops Opsdesk. For each case in
`src/main/resources/evals/golden.yaml`:

1. It sends the question to the model, with a system prompt and **Opsdesk's real tool list** (read from Spring AI's tool
   repository: the same names, descriptions and schemas any client sees).
2. Each tool, if the model calls it, does not run: it throws `ToolChosen` with the tool and its arguments, which ends
   the conversation. The model's **first pick** is what is scored. (Spring AI 2.1 has no switch to "plan tool calls but
   do not run them"; we looked in the jars.)
3. A case passes when the tool is one of the expected ones and every expected argument matches.

Then it measures what the tool list costs: the same short message with and without the tools, using the model's own
token counts. Everything goes into `target/eval-report.txt`.

Two practical rules came from running it in this lab:

- **Pace it.** The first run failed with the gateway's `429: Too many requests: the limit is 20 a minute`. The runner
  waits 3.5 seconds between questions.
- **Stop at the first pick.** A version that answered every tool call with "(not run)" let the model keep calling
  tools, so a question could take several requests; it kept hitting the same limit.

A case in the golden set:

```text
- question: Has anyone picked up the coupon problem on the app?
  tool: search_incidents
  args: {service: CHECKOUT}
```

`tool` can be a list when two tools would both be right (`tool: [search_incidents, service_status]`), and `args` lists
only the arguments that matter.

Check yourself: why must a question never contain the tool's name? (The model would copy it. Engineers do not know tool
names; an eval in their words measures the descriptions, which is the point.)
:::

:::step{type=task task=golden_set title="Your turn: a golden set" file="08-tool-evals/src/main/resources/evals/golden.yaml" line="1-13"}
Grow `golden.yaml` to at least 10 cases over at least 6 tools. Good cases:

1. Come from real questions: the incident channel, the assistant's transcripts, what you would ask at 3 a.m.
2. Include the hard ones: vague ("anything wrong with payments?"), needing knowledge the model lacks ("the coupon
   problem"), overlapping tools ("incidents in November"), names it must find ("the runbook on card gateway timeouts").
3. Accept every right answer: list both tools where both are fine.
4. Expect only what the model can know. We first wrote "update leadership on the settlement problem" expecting
   `summarise_incident` with INC-2038; the model searched payments-api's incidents first, which is right, since nothing
   gave it the id. **When a case fails, check the expectation as well as the model.**

Then run it with the real model (it takes about a minute, and uses 14 requests of your daily budget):

```bash run
cd /workspace/08-tool-evals && mvn -q -o spring-boot:run -Dspring-boot.run.arguments=--opsdesk.eval.run=true; cat target/eval-report.txt
```

Captured in this lab with our 12 cases and the descriptions as they were, gpt-4o-mini, four of the twelve results:

```text
FAIL What should I check first for a stuck settlement batch?
     expected runbook_file{name=payments-api-settlement.md}, got no tool (it answered in words)
FAIL Which incidents did we have in November?
     expected incident_history{}, got incidents_between{from=2023-11-01, to=2023-11-30}
FAIL Has anyone picked up the coupon problem on the app?
     expected search_incidents{service=CHECKOUT}, got search_incidents{service=STOREFRONT, minSeverity=SEV1}
FAIL What do the runbooks say about card gateway timeouts?
     expected runbook_file{name=checkout-gateway-timeouts.md}, got runbook_file{name=payments-api-settlement.md}
8 of 12 right (66%). The tool list: 17 tools, 7022 characters, 1289 prompt tokens on every request.
```

Notice "November" became November **2023**: the model does not know today's date. Press **Check**. It reads your golden
set and checks every case against Opsdesk's real tools (no model is called).
:::

:::step{type=concept title="Reading failures, writing descriptions" file="08-tool-evals/src/main/java/com/opsdesk/IncidentTools.java" line="96-104"}
Each failure points at what the model did not know:

| Failure | What the model lacked | Where to say it |
|---|---|---|
| November went to `incidents_between` | that it holds only incidents since 1 December | its description, pointing to `incident_history` |
| the coupon problem went to storefront | which service covers coupons | `search_incidents`'s `service` parameter: what each service covers |
| the wrong runbook, or none | which files exist | `runbook_file`'s description: every file and its topic |
| answered in words | (the same) | (the same: once it knew the file, it used the tool) |

Fixing descriptions has a price: every word is sent with **every** request, by every client, for every question. The
evaluation measures that too, so a change is a trade you can see: points of accuracy against tokens.

Two more things the runs taught us. First, the model varies: in one run "Is checkout broken right now?" went to
`service_status`, in the next to `search_incidents`; both are right, so the case lists both. Second, one run proves
little: serious teams run each case several times and track the rate.

Check yourself: why put service coverage in the parameter's description rather than the tool's? (It is about that
parameter's values, and every tool with a `service` parameter can carry the same text.)
:::

:::step{type=task task=better_tools title="Your turn: better descriptions" file="08-tool-evals/src/main/java/com/opsdesk/IncidentTools.java" line="96-104"}
1. `incidents_between`: say it covers only incidents opened since 1 December 2026, and that older, resolved incidents are
   in `incident_history`.
2. `search_incidents`, the `service` parameter: what each service covers, like
   `CHECKOUT (cart, coupons, card and UPI payment at checkout), PAYMENTS_API (settlements, refunds, payouts to shops), ...`.
3. `runbook_file` (in `RunbookFiles.java`): list each file with what it covers.

Restart with the eval and compare. Captured in this lab with the finished descriptions, the same 12 cases:

```text
PASS What should I check first for a stuck settlement batch?
     expected runbook_file{name=payments-api-settlement.md}, got runbook_file{name=payments-api-settlement.md}
PASS Which incidents did we have in November?
     expected incident_history{}, got incident_history{service=CHECKOUT}
PASS Has anyone picked up the coupon problem on the app?
     expected search_incidents{service=CHECKOUT}, got search_incidents{service=CHECKOUT}
PASS What do the runbooks say about card gateway timeouts?
     expected runbook_file{name=checkout-gateway-timeouts.md}, got runbook_file{name=checkout-gateway-timeouts.md}
12 of 12 right (100%). The tool list: 17 tools, 7459 characters, 1387 prompt tokens on every request.
```

From 66% to 100% for 98 more prompt tokens on every request (at gpt-4o-mini's input price of $0.15 per million tokens,
about $1.50 per hundred thousand requests). Your run may differ by a case or two: that is the model's variation. Press
**Check**. It reads the three descriptions.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The eval scores 12 of 12. Is Opsdesk's tool design done?
:::
- [ ] Yes: 100% is the maximum
- [x] No: it shows the model does well on these questions, on this run; new questions and repeated runs can still fail
- [ ] Only if the token count went down
:::explain
A golden set is a sample. Keep adding the questions that fail in real use (the assistant's transcripts are one source), run
more than once, and watch the trend.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A case fails: the model searched payments-api's incidents instead of summarising INC-2038, for "update leadership on the
settlement problem". What should you do first?
:::
- [ ] Rename `summarise_incident` so the model prefers it
- [x] Check the expectation: the model did not know the incident id, so searching first was right
- [ ] Remove `search_incidents` from the list
:::explain
We made exactly that mistake in our first golden set. A failing case means "look": sometimes at the description,
sometimes at the expectation.
:::
:::

:::step{type=deep-dive title="Go deeper: evaluations in practice"}
- **Run in CI, with a budget.** An eval costs real requests. Run it on changes to tool names, descriptions or schemas,
  not on every commit, and keep its golden set in the repository next to the code.
- **Beyond the first pick.** Full evaluations run the whole conversation and grade the final answer (with a person, or a
  model with a rubric), as Anthropic's "Writing effective tools for agents" describes. Opsdesk's first-pick eval is the
  cheapest useful layer.
- **Fewer, better tools.** Each tool costs tokens on every request and gives the model one more thing to confuse. When
  two tools overlap (`incidents_between` and `incident_history`), merging them can raise accuracy and cut tokens at once.
- **Clients choose too.** The on-call assistant's filter shows its model only the ten read-only tools; a smaller list is cheaper and easier.
- **Spec and docs:** MCP specification, "Tools" (descriptions and annotations); Anthropic, "Writing effective tools for
  agents" (2025); Spring AI reference, "Tool Calling".
:::

:::step{type=recap}
You can now:

- explain why tool descriptions need tests, and what a golden set is;
- write cases in users' words, with every right answer and only knowable expectations;
- run an evaluation against a real model, paced for rate limits, scoring the first tool pick;
- read failures as missing knowledge, fix descriptions, and weigh accuracy against tokens.

Next, chapter 9: text that Opsdesk returns but did not write, and what happens when it gives orders.
:::
