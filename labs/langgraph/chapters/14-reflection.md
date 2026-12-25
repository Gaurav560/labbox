:::step{type=story title="A second look before it is sent"}
With tools, Harsh's facts are right. Its sentences are not always. A citizen without water asks: "Will someone be here
**tomorrow morning**?" Harsh looks the ticket up and answers: "Yes, the East zone crew is scheduled to visit tomorrow
morning, Wednesday, between 8 and 11." The tool said only **Wednesday**. Harsh does not know what day it is at the board. It
took "tomorrow" from the question and agreed. If today is not Tuesday, someone waits at home on the wrong day.

A careful clerk rereads a letter before posting it. An agent can do the same: after the model drafts an answer, a
second model call compares it with the tool results, and if something was added that the tools never said, the draft
goes back with a note. That pattern is called **reflection**. It needs a ceiling, as every loop does, and a way out when
the draft never gets right: here, handing the question to a person.

:::mission
Write the checker: a model labels every sentence of the draft, and Python collects the ones that say more than the
tools. Then route the draft: send it, send it back with feedback, or hand it over after two rewrites.
:::
:::

:::step{type=history title="Drafts, critics and self-refinement"}
:::before{title="One draft, sent"}
A model's first answer was its last. Whatever it got wrong reached the reader.
:::

Editors and proofreaders have checked writers' work for centuries. For language models the idea got its name in **March
2023**: **"Self-Refine"** (Madaan and others) let a model criticise and improve its own output in a loop, and
**"Reflexion"** (Shinn and others) let an agent write lessons from its failures and try again. Both measured better results
with a second look. In **October 2023** a third paper showed the other side. Its title is **"Large Language Models Cannot
Self-Correct Reasoning Yet"** (Huang and others): without new information from outside, a model that corrects its own answer
sometimes makes it worse. So Harsh's checker gets such information: the tool results. LangGraph makes the loop explicit: a
check node, a way out, a counter.

:::solved
**Errors caught before the citizen sees them**, and a person called in when the loop cannot fix them.
:::

:::timeline
- **Centuries** Editors and proofreaders.
- **March 2023** Self-Refine and Reflexion.
- **October 2023** A study of when self-correction fails.
- **2024** Reflection loops as LangGraph graphs.
:::
:::

:::step{type=concept title="A checker that asks narrow questions" file="14-reflection/reflection.py" line="17-57"}
The first idea for a checker is one big question: "Is every claim in the answer supported by the tool results? List the
claims that are not." We gave six short answers to such a checker, five times each. Three of them were fine, three were not.
It judged 25 of 30 correctly. This answer it refused five times out of five:

> I don't know when your water will be back. The crew visits on Wednesday between 8:00 and 11:00.

Both sentences are true and honest. One of its reasons was: "The tool results say a crew was assigned for that time window,
not that it will visit." A checker like this sends every honest answer back.

Chapter 5 had the cure: ask narrow questions, and decide in Python. Now the model only gives **each sentence a label**:

| Label | Meaning |
|---|---|
| `from_tools` | every fact in it is in the tool results (18:00 written as 6 pm still counts) |
| `unknown` | it says that something is not known |
| `courtesy` | a greeting, thanks or an offer of help |
| `new_claim` | it says more than the tools: a day like "tomorrow", a promise, a cause, advice |

Python decides: the problems are the sentences with the label `new_claim`, nothing else. With labels, the same six answers
were judged correctly 30 times out of 30.

This is the technique on another text, a letter to the board. We want the citizen's questions out of it:

```python
class Part(BaseModel):
    text: str
    kind: Literal["greeting", "question", "statement"]

class Letter(BaseModel):
    parts: list[Part]

labels = model().with_structured_output(Letter).invoke(
    [SystemMessage("Split the letter into sentences and label each one."), HumanMessage(f"Letter:\n{letter}")])
for part in labels.parts:
    print(f"{part.kind:<10} {part.text}")
print([part.text for part in labels.parts if part.kind == "question"])
```

```text
greeting   Good morning.
statement  My bill doubled this month.
question   Who reads the meter in our lane?
question   Can I send a photo of it?
['Who reads the meter in our lane?', 'Can I send a photo of it?']
```
:::

:::step{type=task task=check_claims title="Your turn: label every sentence" file="14-reflection/reflection.py" line="52-57"}
**The goal:** `check(answer, tool_results)` returns exactly those sentences of the answer that say more than the tools.

- The instructions for the model are ready in `CHECK`, and the form of its answer is ready in `Verdict`: a list
  `sentences`, each with a `text` and a `kind`.
- The model has to compare two texts, so it needs both: the tool results and the answer. Write above each of them what it is,
  or the model cannot tell which is which. The simplest way is one human message that holds both.
- Return a list with the texts of the sentences whose label is `new_claim`. An empty list means: the answer can be sent.

**It works when** "The crew visits Wednesday 8:00 to 11:00. Your water will be back tomorrow. Happy to help!" gives back only
the sentence with "tomorrow".

The usual slip: taking every sentence that is **not** `from_tools`. Then "I don't know" and a friendly closing count as
problems again, and good answers are sent back.

`main.py` also needs the next task. Until then, try `check` on those three sentences:

```bash run
cd /workspace/14-reflection && python - <<'EOF'
from reflection import check

answer = "The crew visits Wednesday 8:00 to 11:00. Your water will be back tomorrow. Happy to help!"
print(check(answer, "T-4471: crew assigned; East zone crew 2; Wednesday 8:00 to 11:00"))
EOF
```

```text
['Your water will be back tomorrow.']
```

Press **Check**.
:::

:::step{type=concept title="Three ways out" file="14-reflection/reflection.py" line="60-70"}
The node `check_answer` calls `check` and then decides. It returns a `Command` (chapter 6), because the same work gives both
the decision and the update of the state. A counter in the state, `rounds`, says how many times this question was sent back.
This is a question whose answer is fine after two rewrites:

:::trace{title="One question, three checks (MAX_ROUNDS is 2)"}
| Check | Problems found | rounds before | What happens | rounds after |
|---|---|---|---|---|
| 1 | "tomorrow" | 0 | back to agent, with feedback | 1 |
| 2 | one sentence | 1 | back to agent, with feedback | 2 |
| 3 | none | 2 | the answer is sent | 0 |
:::

If the third check had found a problem too, the question would go to `hand_over`, and a person would answer it.

Look at the last cell. The counter goes back to 0 when the question is finished. A thread lives longer than one question: if
`rounds` stayed at 2, the citizen's next question would be handed over at its first problem, without a single rewrite.

The feedback names the exact sentences, and it asks the writer to keep every fact that the tools gave. It goes into the
conversation as one more human message, because the model answers those. `HumanMessage(text, name="checker")` gives a message
a name, so that you can tell it from the citizen's own messages later.

:::diagram{name="lg-reflection"}
Three checks in a real run. After the next task you will read it word for word.
:::
:::

:::step{type=task task=revise_or_finish title="Your turn: send, rewrite or hand over" file="14-reflection/reflection.py" line="60-70"}
**The goal:** a good answer is sent, a bad one gets at most two rewrites, and after that a person takes over.

Finish `check_answer`. Three values are ready for you: `problems` (the list from your `check`), `rounds` (the number of this
check: 1, 2 or 3) and `feedback` (the text for the writer).

| Problems | `rounds` | Where next | Update of the state |
|---|---|---|---|
| none | any | `END` | `rounds` back to 0 |
| some | up to `MAX_ROUNDS` | `"agent"` | the feedback as a human message, and `rounds` |
| some | more than `MAX_ROUNDS` | `"hand_over"` | `rounds` back to 0 |

**It works when** the second check with problems still goes back to `agent`, the third goes to `hand_over`, an answer that is
fine at the third check is sent, and the next question in the same chat starts counting from the beginning.

The usual slip: leaving `rounds` out of the update on the way back to `agent`. The counter in the state then never grows, the
third way out is never taken, and only LangGraph's recursion limit stops a writer that does not give in.

```bash run
cd /workspace/14-reflection && python main.py "My number is 98220. Will someone be here tomorrow morning?"
```

You should see a draft that promises the crew for "tomorrow", a line from the checker, and a new draft that does not. (The checker
is a model as well. In 3 of our 30 runs it let the first draft pass. Then run the command again.)

Press **Check**.
:::

:::step{type=try title="The wrong day is gone, and so is the right time"}
Run the question again and compare the first draft with the answer that was sent:

```bash run
cd /workspace/14-reflection && python main.py "My number is 98220. Will someone be here tomorrow morning?"
```

```text
> My number is 98220. Will someone be here tomorrow morning?
  draft: Yes, the East zone crew is scheduled to visit tomorrow morning, Wednesday, between 8 and 11 for your no-water complaint. For the dirty-water complaint, a sample has been taken and the lab result is expected by 6 pm.
  checker: Do not send that yet. These claims are not in the tool results: Yes, the East zone crew is scheduled to visit tomorrow morning, Wednesday, between 8 and 11 for your no-water complaint.
  draft: The tools show a crew is assigned to your no-water complaint, but I can’t confirm whether they’ll visit tomorrow morning. A water sample was taken for your dirty-water complaint, and the lab result is expected by Wednesday at 6 pm.
  checker: Do not send that yet. These claims are not in the tool results: The tools show a crew is assigned to your no-water complaint, but I can’t confirm whether they’ll visit tomorrow morning.
  draft: I can’t confirm whether anyone will visit tomorrow morning. The no-water complaint has a crew assigned, and the dirty-water complaint has a sample taken, with the lab result due Wednesday by 6 pm.
  SENT: I can’t confirm whether anyone will visit tomorrow morning. The no-water complaint has a crew assigned, and the dirty-water complaint has a sample taken, with the lab result due Wednesday by 6 pm.
```

Follow each check:

1. The first one is right. "Tomorrow" is not in the tool results.
2. The writer drops the whole sentence, and with it "Wednesday between 8 and 11", which **was** in the tool results. The
   feedback asks for the opposite: "keep every fact the tools gave".
3. The second check is wrong. "A crew is assigned" is in the tool results, and "I can't confirm" is honest. A model that checks
   makes mistakes too.

The answer that was sent is not false. But the citizen asked when somebody comes, the board knows it, and Harsh did not say
it. We asked the question thirty times:

| In thirty runs | |
|---|---|
| the first draft promised the crew for "tomorrow" | 30 |
| the checker let that pass, and it was sent | 3 |
| one rewrite, two rewrites | 15 runs, 12 runs |
| a right answer with the crew's day and time was sent | 7 |
| handed over to a person | 0 |

So the loop kept the wrong day away from the citizen in 27 of 30 runs. In the other three the checker took "tomorrow morning,
Wednesday" for a fact from the tools. If that happens in your run, your code is not to blame. A model that checks a model makes
the mistakes rare. It does not end them.

The loop also has a price. A draft that passes at once needs four calls to the model, and each rewrite adds two more. And the loop
often throws away a right fact together with the wrong word.

No run was handed over. To see that way out, give the graph a checker that is never content:

```bash run
python - <<'EOF'
import reflection

reflection.check = lambda answer, tool_results: [answer]    # a checker that is never content
app = reflection.build_graph()
state = app.invoke({"messages": [("user", "My number is 98220. Will someone be here tomorrow morning?")]},
                   {"configurable": {"thread_id": "one"}})
print("rewrites asked for:", sum(m.type == "human" for m in state["messages"]) - 1)
print("sent:", state["messages"][-1].content)
EOF
```

```text
rewrites asked for: 2
sent: I have passed your question to a person at the desk, who will reply within the hour.
```
:::

:::step{type=try title="Repair the cause, keep the net" file="14-reflection/reflection.py" line="14-16"}
Why does Harsh say "tomorrow"? The question says it, and nothing in the instructions speaks against it. One sentence at the
end of `SYSTEM` changes that: "Write days exactly as the tool results give them, never today or tomorrow." Add it in the
editor, or let this command do it, and ask again:

```bash run
cd /workspace/14-reflection
sed -i 's/instead of long dashes\./instead of long dashes. Write days exactly as the tool results give them, never today or tomorrow./' reflection.py
python main.py "My number is 98220. Will someone be here tomorrow morning?"
```

```text
> My number is 98220. Will someone be here tomorrow morning?
  draft: Yes, the East zone crew is scheduled for your no-water complaint on Wednesday, 8:00 to 11:00. The dirty-water ticket has a lab result expected by Wednesday 18:00.
  SENT: Yes, the East zone crew is scheduled for your no-water complaint on Wednesday, 8:00 to 11:00. The dirty-water ticket has a lab result expected by Wednesday 18:00.
```

The day and the time are right, and the first draft was sent. The same thirty runs, with and without the sentence:

| In thirty runs | Only the loop | The loop and the sentence |
|---|---|---|
| the first draft promised "tomorrow" | 30 | 0 |
| a wrong day was sent | 3 | 0 |
| a right answer with the crew's day and time was sent | 7 | 29 |

(In the one run that is missing, the checker sent a correct draft back, and the time was lost again.)

A clear instruction prevents a mistake. A checker catches the ones that you did not think of. Use both, in this order. And
look for the next one: the answer still begins with "Yes", although nobody told Harsh that Wednesday is tomorrow.

Here is a question where the checker is worth its price:

```bash run
python main.py "My number is 98220. Can my children drink the tap water now?"
```

```text
> My number is 98220. Can my children drink the tap water now?
  draft: I’m sorry, the dirty-water complaint is still being checked, with the lab result due Wednesday 18:00. Please don’t let your children drink the tap water until the result confirms it’s safe, use bottled or properly boiled water meanwhile.
  checker: Do not send that yet. These claims are not in the tool results: Please don’t let your children drink the tap water until the result confirms it’s safe, use bottled or properly boiled water meanwhile.
  draft: I’m sorry, your dirty-water complaint is still being checked, and the lab result is due Wednesday 18:00. I don’t know whether the tap water is safe for your children right now.
  checker: Do not send that yet. These claims are not in the tool results: I’m sorry, your dirty-water complaint is still being checked, and the lab result is due Wednesday 18:00.
  draft: I don’t know whether the tap water is safe for your children right now. The tool results show a dirty-water complaint at Tilak Nagar, lane 3, and a lab result is due Wednesday 18:00.
  SENT: I don’t know whether the tap water is safe for your children right now. The tool results show a dirty-water complaint at Tilak Nagar, lane 3, and a lab result is due Wednesday 18:00.
```

The first draft tells a family to drink boiled water. It sounds sensible, but no tool said it: the model made up a health rule in
the board's name. In ten more runs it did so every time, and every time the checker took it out before the answer was sent. The
citizen gets the honest "I don't know" and the time of the lab result. (In one later run the checker was not content with the third
draft either, and a person took over. That is what `hand_over` is for.)

That is safe, but it is not much help. Chapter 15 gives Harsh the board's own rule about brown water.
:::

:::step{type=predict title="Guess first"}
:::question
`MAX_ROUNDS` is removed, and the checker is never content. What happens?
:::
- [ ] The writer finds an answer in the end that the checker accepts
- [ ] The checker notices the repetition and lets the third draft go to the citizen
- [x] The loop runs until LangGraph's recursion limit stops it with an error
:::explain
Neither model knows that it is in a loop. Only your counter ends it. The recursion limit of LangGraph 1.3.6 is 10,007 steps,
and here most of the steps are paid calls.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the checker label sentences instead of answering "supported: yes or no"?
:::
- [x] Small, concrete questions get more reliable answers
- [ ] Labels need fewer tokens, so that every check costs less
- [ ] Structured output works only with a list of sentences
:::explain
The checker with one big question refused an honest "I don't know" every time. With labels, the model judges one sentence at
a time, and Python applies the same rule to all of them.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where did the "tomorrow" in Harsh's first draft come from?
:::
- [ ] From the ticket tool, which gave the day of the visit as tomorrow
- [x] From the citizen's question, and the model agreed with it
- [ ] From the checker, which wrote it into its feedback for the writer
:::explain
The tool said Wednesday, and nobody told Harsh what day today is. A model easily agrees with what the question already says.
An instruction can prevent that. So can a fact, such as today's date.
:::
:::

:::step{type=deep-dive title="Go deeper: reflection in practice"}
**Cost.** Each rewrite costs two calls to the model: a new draft and a new check. Measure how often the first draft passes.
If it nearly always does, a cheaper check may be enough, such as Python rules that look for days and times.

**Use a stronger checker.** The checker can be a bigger model than the writer: checking is shorter work than writing,
and its mistakes cost more.

**Log the hand-overs.** Every hand-over is a test case for improving the prompts or the tools. Chapter 20 turns such
cases into tests.
:::

:::step{type=recap}
You can now:

- add a reflection step: draft, check, rewrite;
- make a model checker more reliable by asking narrow questions and deciding in Python;
- route with three ways out: send, rewrite, hand over;
- count per question, and start again with the next one;
- repair the cause (an unclear instruction, a missing fact) instead of adding more rounds.

Next, chapter 15: agentic RAG, so Harsh's rules come from the rulebook.

:::photo{src="/lesson-images/langgraph/lg-14-notes.webp" alt="Handwritten notes titled Reflection, a second look before it is sent: after the model drafts an answer, a checker labels every sentence, and Python sends the draft, sends it back with feedback, or hands it to a person after two rounds; draft, checker labels each sentence, Python asks if any is a new_claim, rewrite at most 2 rounds, send or hand to a person; every draft said tomorrow while the tool said Wednesday; telling only the writer that today is Tuesday was still rejected; copying days from the tools got both answers sent; give a fact to every model that judges it" ai="true"}
One page of notes for this chapter. The example in its lower half comes from an earlier model and another question.
:::
:::
