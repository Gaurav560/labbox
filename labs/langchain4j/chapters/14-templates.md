:::step{type=story title="The same announcement, two hundred times a day"}
Every delay at every station needs an announcement, in English and in Marathi, calm, with one apology. The
announcement team wrote the perfect prompt for it once. Then they started copying it and changing the train's name by
hand, and within a week there were five versions: one forgot the Marathi, one apologised three times, one said
"platform" where it meant "destination".

A good prompt is worth reusing exactly, with only the facts changed. That is a **prompt template**: fixed wording with
named blanks, filled in at run time. Setu needs two kinds today: a template you fill in your own code, and a template
built into an AI Service method.

:::mission
Fill the delay announcement template from Java, then give the station desk a user message template whose blanks come
from its method's parameters.
:::
:::

:::step{type=concept title="Named blanks: {{train}}, {{destination}}, {{minutes}}" file="14-templates/src/main/java/com/setu/Announcements.java" line="10-12"}
A LangChain4j `PromptTemplate` is text with variables in double curly braces:

```java
static final PromptTemplate DELAY = PromptTemplate.from(
        "Write one short, calm station announcement in English and Marathi: the {{train}} to {{destination}} "
                + "is running {{minutes}} minutes late. Apologise once.");
```

This one is in your project. Here is how a template is filled, on another one (only to read): a note about lost property.

```java
PromptTemplate found = PromptTemplate.from(
        "Write one friendly sentence for the notice board: somebody found a {{item}} at {{place}}.");
Prompt prompt = found.apply(Map.of("item", "blue umbrella", "place", "Karjat"));
System.out.println(prompt.text());
// Write one friendly sentence for the notice board: somebody found a blue umbrella at Karjat.
```

`apply` takes a map: each key is the name of a blank, without the braces, and each value is what goes in. It returns a
`Prompt`. Its `text()` is the finished string, and `toUserMessage()` turns it straight into a `UserMessage`.

Three rules keep templates safe:

1. **Every variable needs a value.** A blank with no value in the map is an error, not an empty string, so a typo in
   a key fails loudly instead of sending "somebody found a {{itme}} at Karjat". The error says which blank it is:
   `IllegalArgumentException: Value for the variable 'item' is missing`.
2. **Values are inserted as text.** Whatever a passenger typed goes in as words in the prompt. It cannot change the
   template, but the model still reads it, so it can still try to give the model instructions (prompt injection,
   chapter 25).
3. **Keep the template constant.** One tested wording, many uses: that is the point.

**Check yourself:** where does the number 25 in "running 25 minutes late" come from? (From the `minutes` value in the
map, at run time: the template only says where it goes.)
:::

:::step{type=history title="From few-shot examples to prompt engineering"}
In **May 2020** OpenAI's GPT-3 paper had a title that changed how people used models: **"Language Models are Few-Shot
Learners"**. It showed that you did not need to retrain a model for a new task: put a description and a few examples
in the prompt ("few-shot"), and the model continued the pattern.

:::before{title="A model per task"}
Before that, a new language task (classify complaints, write announcements) meant collecting thousands of labelled
examples and training or fine-tuning a model for it. Each task had its own model.
:::

Suddenly the prompt was the program, and the work of writing prompts that behave reliably got a name: **prompt
engineering**. Teams quickly learned what programmers already knew about code: copy-paste breeds bugs, so prompts
became templates, kept in files, versioned and reviewed.

:::solved
**One tested prompt, many uses.** Templates separate what stays fixed (the wording that works) from what changes (the
facts of each case).
:::
:::

:::step{type=task task=prompt_template title="Your turn: fill the template" file="14-templates/src/main/java/com/setu/Announcements.java" line="17-21"}
Finish `Announcements.delayPrompt(train, destination, minutes)`: fill the three blanks of `DELAY` from the three parameters,
and return the finished text. For `delayPrompt("Konkan Breeze", "Ratnagiri", 25)` that is:

```text
Write one short, calm station announcement in English and Marathi: the Konkan Breeze to Ratnagiri is running 25 minutes late. Apologise once.
```

The minutes are an `int`; a value in the map does not have to be a text.

The usual slip: returning the `Prompt` as text, with `toString()`. That is the object's description,
`Prompt { text = "Write one short ..." }`, not the sentence.

Press **Check**.
:::

:::step{type=concept title="Templates inside an AI Service" file="14-templates/src/main/java/com/setu/StationDesk.java" line="6-13"}
In an AI Service, the template goes in the `@UserMessage` annotation, and the method's parameters fill it. The note about
lost property as a service (only to read):

```java
@UserMessage("Write one friendly sentence for the notice board: somebody found a {{item}} at {{place}}.")
String notice(@V("item") String item, @V("place") String place);
```

`@V("item")` says "this parameter's value goes in the `{{item}}` blank". When a method has a single parameter and
no `@V`, its value is called `{{it}}`: `@UserMessage("Translate to Marathi: {{it}}") String translate(String text);`.

`StationDesk` needs the same: today its method `ask` has a station and a question, and no sentence that joins them.

Why does Setu need the station at all? Because the same question means different things in different places: "How do
I get to the town centre?" has one answer at Lonavala and another at Ratnagiri. Putting the station in the prompt is
**context**, the same idea as grounding in chapter 11, on a small scale.

If you forget a `@V`, LangChain4j stops at once with an error that names the parameter: "The parameter
'station' in the method 'ask' of the class com.setu.StationDesk must be annotated with either
dev.langchain4j.service.UserMessage, dev.langchain4j.service.V, ...". With two or more parameters, each one must say
which blank it fills. (That is also the error you get if you run the program before the next task.)
:::

:::step{type=task task=template_service title="Your turn: a template on the station desk" file="14-templates/src/main/java/com/setu/StationDesk.java" line="8-12"}
In `StationDesk.java`, finish the method `ask`, so that the model reads the station and the question in one sentence. For
`ask("Lonavala", "Where is the cloakroom?")` the user message must be exactly:

```text
A passenger at Lonavala station asks: Where is the cloakroom?
```

Put that sentence on the method as a template with two named blanks, and say for each of the two parameters which blank it
fills. Both annotations are imported from `dev.langchain4j.service`.

The usual slip: two names that do not match, such as `@V("stationName")` for the blank `{{station}}`. Then nobody fills
the blank, and the call fails with "Value for the variable 'station' is missing".

Now run it. The program prints the finished announcement prompt and its answer, then asks both station desks the same question:

```bash run
cd /workspace/14-templates && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Two templates at work" file="14-templates/src/main/java/com/setu/ShortForm.java" line="18-26"}
One real run. The prompt is the same for you, the answers will differ:

```text
$ mvn -q compile exec:java
PROMPT: Write one short, calm station announcement in English and Marathi: the Konkan Breeze to Ratnagiri is running 25 minutes late. Apologise once.
English: The Konkan Breeze to Ratnagiri is running 25 minutes late. We apologise for the delay.

मराठी: रत्नागिरीला जाणारी कोकण ब्रीझ २५ मिनिटे उशिराने धावत आहे. गैरसोयीबद्दल आम्ही दिलगीर आहोत.

At Lonavala: Lonavala station is close to the town centre. You can walk there in about 10–15 minutes, or take an auto-rickshaw from outside the station.

At Ratnagiri: From Ratnagiri station, take an auto-rickshaw or taxi to the town centre. Ask the driver for the main market or bus stand, depending on where you’re headed.
```

The announcement prompt is exactly the template with the three values in place, and the model followed every part
of it: English, Marathi, one apology in each. The station desk answered the same question differently for Lonavala and
Ratnagiri, because the station travelled in the prompt.

Is the walk in Lonavala really 10 to 15 minutes? Nobody checked. The model knows Indian towns in general, not Sahyadri Rail's
stations, and its details change from run to run. Facts from the railway's own documents come in chapter 23.

**A template can also show what you want.** The station's lost-property book has a short form of its own: `MM/3 UMBRELLA blue`
is a blue umbrella from the Monsoon Mail, coach 3. You could explain its rules to the model. It is easier to give it two finished
examples and then the new case. This is the **few-shot** prompt of the history step:

```text
Write this lost-property report in the short form of our station book. Answer with the short form only.
Report: A blue umbrella was found on the Monsoon Mail, in coach 3.
Short form: MM/3 UMBRELLA blue
Report: Someone left a school bag with a red strap on the Ghat Express, coach 7.
Short form: GE/7 BAG school, red strap
Report: {{report}}
Short form:
```

`ShortForm.java` has this template, and the same one without the examples. It asks with both:

```bash run
cd /workspace/14-templates && mvn -q compile exec:java -Dexec.mainClass=com.setu.ShortForm
```

```text
> On the Konkan Breeze, coach 2, a passenger found a black phone with a broken screen.
  told:  Konkan Breeze, Coach 2: Black phone, broken screen, found by passenger.
  shown: KB/2 PHONE black, broken screen
> A child's green shoe was left on the Ghat Express in coach 5.
  told:  Child’s green shoe left on Ghat Express, coach 5.
  shown: GE/5 SHOE child, green
```

Without examples the model can only guess what "short form" means at your station. With them it writes two letters for the train,
even for the Konkan Breeze, which is in neither example, and capitals for the thing. We ran it eleven times, and
the two short forms were the same every time. The price is 64 more input tokens for each report.
:::

:::step{type=predict title="Guess first"}
:::question
A passenger types `{{station}}` into the question box. What reaches the model?
:::
- [ ] The station's name, because the template fills it in
- [ ] Nothing: LangChain4j stops with an error message
- [x] The text `{{station}}`, just as it was typed
:::explain
Filling happens once, on the template. What the passenger typed is just a value: with the template "At {{station}}: {{question}}",
the station Pune and the question "Is {{station}} near?", the result is "At Pune: Is {{station}} near?". It is still text
the model reads, which is why chapter 25 guards the input.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A method has one parameter and no `@V`. What is its template variable called?
:::
- [x] {{it}}
- [ ] {{value}}
- [ ] {{arg0}}
:::explain
`{{it}}` is LangChain4j's name for the single parameter. With two or more, name each with `@V`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does a missing template value fail loudly instead of leaving the blank empty?
:::
- [ ] So that no tokens are spent on an empty line
- [x] So that a typo is noticed at once
- [ ] So that the model can ask for the missing value
:::explain
A broken prompt still gets an answer, just a worse one, and nobody notices. Failing fast is safer.
:::
:::

:::step{type=deep-dive title="Go deeper: templates in production"}
**Built-in variables.** LangChain4j fills `{{current_date}}`, `{{current_time}}` and `{{current_date_time}}` for you. A model
that reads "this Saturday" needs to know what day it is today; chapter 15 tells it so in the template.

**Templates from files.** `@UserMessage(fromResource = "announcement.txt")` loads a template like a system message.

**More examples?** In an AI Service, examples go into the `@UserMessage` or the system message like any other text. They travel
with every call and are paid for every time. So measure whether a third or a fourth one still makes the answers better
(chapter 26).

**Versioning prompts.** Teams keep prompts in files under version control and record which version produced each
answer, so a change in behaviour can be traced to a change in wording.
:::

:::step{type=recap}
You can now:

- write a `PromptTemplate` with named blanks and fill it from a map;
- put a template on an AI Service method with `@UserMessage`, filled by `@V` parameters or `{{it}}`;
- show a model what you want with two or three finished examples in the template (few-shot);
- explain why templates beat copy-pasted prompts, and what a value can and cannot do;
- add context (like the station) so the same question gets the right answer.

Next, chapter 15: answers your code can use directly. Records, enums and JSON schemas instead of free text.

:::photo{src="/lesson-images/langchain4j/l4j-14-notes.webp" alt="Sketchnote, Prompt templates (fixed words, named blanks): Write a good prompt once, with blanks like station in double braces. Fill the blanks for each case; never copy and edit the prompt. The flow: Template, Values, apply(), Finished prompt. What we found: a missing value fails: is missing; @V station fills the station blank; a typed blank stays plain text; same question, two stations, two answers." ai="true"}
One page of notes for this chapter.
:::
:::
