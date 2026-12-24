:::step{type=story title="Less glue, more Setu"}
Look back at Part 2. Every feature took the same glue code: build a `SystemMessage`, build a `UserMessage`, call
`model.chat(...)`, dig the text out of `response.aiMessage().text()`. Real applications have dozens of AI features
(answer a question, extract a booking, classify a complaint, write an announcement), and repeating that glue for
each one is how bugs creep in.

LangChain4j's answer is its most loved feature: **AI Services**. You describe what you want as a plain Java
**interface**, a method with a question in and an answer out, and LangChain4j writes the implementation. From this
chapter on, Setu is built mostly from interfaces.

:::mission
Turn Setu into an AI Service: an interface LangChain4j implements, with its instructions loaded from a file by an
annotation.
:::
:::

:::step{type=concept title="An interface, and a proxy that implements it"}
An AI Service starts with an interface. This one writes the announcements for the platforms (only to read; it is not in your
project):

```java
public interface Announcer {
    @SystemMessage("You write platform announcements for a railway: one sentence, polite and clear.")
    String announce(String news);
}

Announcer announcer = AiServices.create(Announcer.class, model);
String text = announcer.announce("Platform 2 is closed for repairs until Friday.");
```

`text` is then, for example, "Please note that Platform 2 is closed for repairs until Friday; please use the other platforms."

There is no class that implements `Announcer` in any file. At run time, `AiServices.create` builds a **proxy**: an
object Java generates on the fly, which implements the interface by sending every method call to a handler. For
`announce("Platform 2 is closed ...")`, LangChain4j's handler:

1. reads the annotations on the method (`@SystemMessage`, and later `@UserMessage`);
2. builds the messages: the annotation's text as the system message, the argument as the user message;
3. calls the `ChatModel`;
4. converts the answer to the method's return type (a `String` here; a record or an enum in chapter 15).

Setu becomes such a service too: an interface `Assistant` with one method, `chat`.

:::diagram{name="l4j-ai-service"}
This chapter's real call, from the program and the gateway's log.
:::

The documentation compares it to **Spring Data JPA** and **Retrofit**: declare an interface, let the library implement
it. If you have written a Spring Data repository (`interface ProductRepository extends JpaRepository<...>`), this is
the same idea for language models.

**Check yourself:** where is the code that sends the announcer's system message? (In LangChain4j's proxy: your code only
declares it with an annotation.)
:::

:::step{type=example title="Worked example: an AI Service for one job" file="13-ai-services/src/main/java/com/setu/Desk.java" line="12-16"}
An AI Service is usually one interface per job. Here is one that writes a polite reply to a complaint (only to read;
it is not in your project):

```java
interface ComplaintWriter {
    @SystemMessage("You write short, warm replies to railway complaints. Never promise compensation.")
    String reply(String complaint);
}

ComplaintWriter writer = AiServices.create(ComplaintWriter.class, model);
String text = writer.reply("The 7:15 was late again!");
```

What it really wrote:

```text
I’m sorry the 7:15 was late again. I understand how frustrating it is when delays keep happening.
```

`AiServices.create` takes the interface and the model, and it is the short form. When you need more (a memory in chapter 17,
tools in chapter 19, retrieval in chapter 23) you use the builder, which takes one setting after the other:
`AiServices.builder(ComplaintWriter.class).chatModel(model).build()`.
:::

:::step{type=task task=ai_service title="Your turn: let LangChain4j implement Setu" file="13-ai-services/src/main/java/com/setu/Desk.java" line="12-16"}
`Assistant` is only an interface: nobody has written its `chat` method. Finish `Desk.assistant(model)`: return an object that
implements `Assistant` and sends each question to `model`. LangChain4j makes this object, as it did for the announcer and
the complaint writer.

The usual slip: `new Assistant()`. Java cannot create an object from an interface: "com.setu.Assistant is abstract; cannot be
instantiated". And do not write the class yourself: only LangChain4j's object reads the annotation that you add in the next task.

Press **Check**.
:::

:::step{type=concept title="Instructions as annotations" file="13-ai-services/src/main/java/com/setu/Assistant.java" line="4-9"}
Open `Assistant.java`. The method has no instructions yet, so Setu would answer as a generic assistant. LangChain4j
reads two annotations from AI Service methods. The first one has two forms:

| Annotation | What it becomes | Example |
|---|---|---|
| `@SystemMessage("...")` | The system message | `@SystemMessage("You are Setu...")` |
| `@SystemMessage(fromResource = "...")` | The system message, read from a file on the classpath | `@SystemMessage(fromResource = "announcer.txt")` |
| `@UserMessage("... {{it}}")` | The user message, as a template (chapter 14) | `@UserMessage("Translate to Marathi: {{it}}")` |

Keeping instructions in a resource file has real advantages: the prompt is a text file anyone can review in a pull
request, it can be long without cluttering Java, and you can change wording without touching code. Setu's
instructions are in `src/main/resources/setu-system.txt`, the same text as Part 2. "On the classpath" means that Maven puts
everything from `src/main/resources` beside your compiled classes, so the program finds the file by its name alone.

Careful with the import: `dev.langchain4j.service.SystemMessage` is the **annotation**;
`dev.langchain4j.data.message.SystemMessage` is the message class from chapter 9. Same name, different packages.
:::

:::step{type=task task=system_annotation title="Your turn: give the interface its instructions" file="13-ai-services/src/main/java/com/setu/Assistant.java" line="6-8"}
Give `chat` in `Assistant.java` its instructions: with every question, the text of `setu-system.txt` must travel as the system
message. You need one annotation on the method and its import; the method itself stays as it is.

The usual slip: importing the message class, `dev.langchain4j.data.message.SystemMessage`. It is not an annotation, and
the compiler says so: "dev.langchain4j.data.message.SystemMessage cannot be converted to java.lang.annotation.Annotation".

Now run it:

```bash run
cd /workspace/13-ai-services && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="A class nobody wrote"}
One real run. The number behind `$Proxy` can be another one for you:

```text
$ mvn -q compile exec:java
jdk.proxy3.$Proxy29
Hello! I’m Setu, Sahyadri Rail’s help desk assistant. I can help with questions about our railway and your journey between Pune, Lonavala, Karjat, and Ratnagiri.
```

The first line is the class of `setu`: `jdk.proxy3.$Proxy29`, generated by the JDK at run time. Nobody wrote it, and
yet it answers as Setu, in the voice of `setu-system.txt`. Everything you did by hand in chapters 7 to 9 (messages,
the call, reading the answer) now happens inside that proxy.

Did the file really travel? Look at the gateway's log:

```bash run
lab requests --last
```

The first message of the request has the role `system`, and its content is your file, up to the line break at its end
(`\n`).
:::

:::step{type=predict title="Guess first"}
:::question
You add a second method to `Assistant`: `String translate(String text);`, with no annotations. What does calling it do?
:::
- [x] The model gets the text, without any instructions
- [ ] The program does not compile: one method is the limit
- [ ] The model translates, because the method is called that
:::explain
An AI Service can have many methods; each is its own prompt. The method name means nothing to the model: without a
`@SystemMessage` or a `@UserMessage` template saying what to do, the model just sees the text.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `AiServices.create(Assistant.class, model)` return?
:::
- [ ] A new Java source file with the class `Assistant`
- [ ] The `ChatModel` itself, under another name
- [x] An object that calls the model for you
:::explain
A proxy: an object made at run time that implements your interface. It is a normal object: you can pass it around, inject it,
or replace it with a fake in tests (chapter 26).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why keep the system prompt in a resource file?
:::
- [ ] The model reads a file faster than a Java string
- [x] It can be read and changed without touching Java code
- [ ] An annotation cannot hold a text of more than one line
:::explain
Prompts are part of your application's behaviour. Treat them like code: versioned, reviewed, tested.
:::
:::

:::step{type=deep-dive title="Go deeper: what else an AI Service method can take and return"}
**Return types.** `String`, `AiMessage`, `Result<T>` (the answer plus token usage and sources), records, enums,
`boolean`, lists, and `TokenStream` for streaming (chapter 16).

**Parameters.** The user message, template variables with `@V` (chapter 14), a `@MemoryId` (chapter 17), images and
other content with `@UserMessage ImageContent`, and `ChatRequestParameters` to override temperature per call.

**System message providers.** `AiServices.builder(...).systemMessageProvider(memoryId -> ...)` chooses the
instructions at run time, for example per language or per customer type.

**Chains are legacy.** LangChain4j started with "chains" like the Python library; the documentation now marks them
legacy because they were too rigid. AI Services replaced them.
:::

:::step{type=recap}
You can now:

- describe an AI feature as a Java interface and let `AiServices` implement it;
- explain the proxy: annotations in, messages built, model called, answer converted;
- attach instructions with `@SystemMessage`, inline or from a resource file;
- tell the `SystemMessage` annotation from the `SystemMessage` class.

Next, chapter 14: prompt templates. The same instructions, with blanks filled in for each passenger and station.

:::photo{src="/lesson-images/langchain4j/l4j-13-notes.webp" alt="Sketchnote, AI Services (an interface LangChain4j implements): Declare what you want as a Java interface. AiServices.create makes an object that builds the messages and calls the model for you. The flow: interface Assistant, AiServices.create, Proxy, Answer as a String. What we found: the class was jdk.proxy3.$Proxy28: nobody wrote it; @SystemMessage loads setu-system.txt; two classes named SystemMessage: import the annotation; prompts live in files, reviewed like code." ai="true"}
One page of notes for this chapter. (The proxy's number is 29 in our newest run.)
:::
:::
