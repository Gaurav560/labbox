:::step{type=story title="What did I just tell you?"}
A passenger writes: "My name is Meera and I am travelling to Karjat with my grandmother." Setu answers warmly. Then
she asks: "Can she get a lower berth?" and Setu replies: "Who would you like a lower berth for?"

Every call to a model starts from nothing (chapter 4): the model has no memory of the call before. ChatGPT seems to
remember because the app sends the whole conversation again with every new message. Setu needs the same: a **chat
memory**, kept by your application, sent with each request. And because Setu talks to hundreds of passengers at once,
it needs one memory **per passenger**, never mixed up.

:::mission
Give Setu a memory of the conversation, then give every passenger their own.
:::
:::

:::step{type=concept title="ChatMemory: the conversation, kept for you"}
A `ChatMemory` holds the messages of one conversation. When an AI Service has one, every call:

1. takes **all** the messages in the memory (the system message first) and puts the new question behind them;
2. sends this list to the model;
3. adds the question and the model's answer to the memory.

So the model sees the history every time, exactly as in chapter 9's manual
`model.chat(system, firstQuestion, firstAnswer, secondQuestion)`, but nobody writes that list by hand.

A memory cannot grow forever: the context window has a limit, and every remembered token is paid for on every call
(chapter 12). LangChain4j has two policies, the same sliding window you built in chapter 4:

| Memory | Keeps | Use when |
|---|---|---|
| `MessageWindowChatMemory` | The last N messages | Prototypes and short chats |
| `TokenWindowChatMemory` | The newest messages that fit in N tokens (with a `TokenCountEstimator`) | Production: it controls cost directly |

The system message is special: it is kept even when old messages are evicted, so Setu never forgets who it is. It
does count as one of the N, though. "Evicted" means thrown out of the memory to make room for a newer message.

:::diagram{name="l4j-memory-window"}
A real `MessageWindowChatMemory` with a limit of 10, filled with a system message and six questions
and answers.
:::

**Check yourself:** with a window of 10 messages and a system message, what happens to the passenger's first message
after 6 questions and 6 answers? (It has been evicted. 13 messages do not fit in 10, the system message
stays, so the oldest three go: the first question, its answer, and the second question. The kept history then starts
with an answer whose question is gone, which can confuse the model; a token window or a summary handles the edge more
gently.)
:::

:::step{type=example title="Worked example: a memory on the builder" file="17-memory/src/main/java/com/setu/Memories.java" line="13-17"}
A memory goes on the AI Service builder (only to read; it is not in your project):

```java
ComplaintWriter writer = AiServices.builder(ComplaintWriter.class)
        .chatModel(model)
        .chatMemory(MessageWindowChatMemory.withMaxMessages(20))
        .build();
```

`AiServices.create(...)` from chapter 13 is the short form with no memory. The builder takes the same model plus any
extras: a memory today, tools in chapter 19, a content retriever in chapter 23.

One memory like this is **shared by every call** of that AI Service: fine for a command-line chat with one user,
wrong for a help desk with many.
:::

:::step{type=task task=window_memory title="Your turn: a memory for Setu" file="17-memory/src/main/java/com/setu/Memories.java" line="13-17"}
`Memories.assistant(model)` makes an `Assistant` that forgets everything between two questions. Give it **one memory that keeps
the last 10 messages**. The short form `AiServices.create` has no place for a memory, so build Setu the way the complaint
writer is built above.

What must work: after "My name is Meera.", the question "What is my name?" reaches the model together with the first question and
its answer. And after many questions, a request has never more than 11 messages: the 10 in the memory, and the new question.

The usual slip: building a new memory inside each call. Every call then starts empty, and Setu forgets Meera between
her two questions.

Press **Check**.
:::

:::step{type=concept title="One memory per passenger: @MemoryId" file="17-memory/src/main/java/com/setu/PassengerDesk.java" line="8-12"}
For many users, each conversation needs its own memory, chosen by an id. In the interface, `@MemoryId` marks the parameter that
says whose conversation it is. Setu's `PassengerDesk` has it already:

```java
String chat(@MemoryId String passenger, @UserMessage String message);
```

The builder then needs a **`ChatMemoryProvider`** instead of one memory: a function from an id to that id's memory.
LangChain4j calls it the first time it sees an id, and reuses the memory for every later call with the same id. Here is one for
another desk, where each complaint has a number and a conversation of its own (only to read):

```java
interface ComplaintDesk {
    String reply(@MemoryId int complaint, @UserMessage String message);
}

ComplaintDesk desk = AiServices.builder(ComplaintDesk.class)
        .chatModel(model)
        .chatMemoryProvider(number -> MessageWindowChatMemory.builder().id(number).maxMessages(30).build())
        .build();
```

Read `number -> ...` as "for this number, make this memory". The builder of the memory takes the number of messages to keep, and
the id, so that the memory knows whose it is. In this chapter nothing depends on the id yet. It matters as soon as all memories
are kept in one database: each one is saved under its id, and memories without an id are all saved under the same name, `default`.

At the passengers' desk, Ravi's messages go to Ravi's memory, Asha's to Asha's, and a request for Ravi never contains a word
Asha said. The id can be anything that identifies a conversation: a user id, a session id, a phone number's hash.

By default these memories live in the JVM's memory and vanish on restart. A `ChatMemoryStore` (for example backed by
a database or Redis) makes them persistent: `MessageWindowChatMemory.builder()...chatMemoryStore(store)`.
:::

:::step{type=task task=memory_per_passenger title="Your turn: a memory per passenger" file="17-memory/src/main/java/com/setu/Memories.java" line="19-24"}
`Memories.desk(model)` makes the `PassengerDesk` for all passengers at once, and it cannot answer yet: "In order to use
@MemoryId, please configure the ChatMemoryProvider". Finish it: **each passenger's id gets a memory of its own, with 10 messages**.
Give each memory its id too. (Check cannot see that part; the step above says when it matters.)

What must work: Ravi's second question is sent together with his first, and never together with anything Asha wrote.

The usual slip: one memory with `.chatMemory(...)`, because it worked in the first task. LangChain4j accepts it, and then
everybody shares one history. We tried it: Ravi wrote that he had lost his umbrella, Asha asked "What did I lose?", and she got the
answer "You lost your umbrella on the Monsoon Mail."

Now run it. The program lets Meera ask two questions, then Ravi and Asha one each about the past:

```bash run
cd /workspace/17-memory && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Meera, Ravi and Asha"}
One real run. Your words will differ:

```text
$ mvn -q compile exec:java
> My name is Meera and I am travelling to Karjat with my grandmother.
Welcome, Meera! I hope you and your grandmother have a pleasant journey to Karjat.
> What is my name, and where am I going?
Your name is Meera, and you’re travelling to Karjat.

> (ravi) What did I lose?
You lost your umbrella on the Monsoon Mail.
> (asha) What did I lose?
I’m not sure what you may have lost. Was it something left on a Sahyadri Rail train or at a station?
```

Meera's second question only makes sense with the first, and Setu answered it: her name and Karjat, from the memory.
Then the part that matters for a real help desk: Ravi and Asha asked the same question, "What did I lose?". Ravi got
his umbrella back from his own history; Asha, who never lost anything, got a question back. Two
conversations, one AI Service, no mixing.
:::

:::step{type=predict title="Guess first"}
:::question
Setu runs as one shared memory (not per passenger) on a website. Two passengers chat at the same time. What happens?
:::
- [x] Their messages mix, and one may see the other's details
- [ ] Nothing bad: the model knows which of the two is writing
- [ ] The second passenger waits until the first has finished
:::explain
A single memory is one conversation. On a multi-user system that is a privacy bug. Use @MemoryId and a provider.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does a chat memory have a limit?
:::
- [ ] A Java list cannot hold more messages than that
- [x] Every remembered message is paid for in every call
- [ ] A model refuses a conversation with too many turns
:::explain
Memory is sent again with every call, not stored inside the model. A longer memory means bigger, slower and dearer requests,
and at some point the context window is full.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What happens to the memories when Setu restarts?
:::
- [ ] The provider of the model keeps them for a month
- [ ] They are in `setu-system.txt`, ready for the next start
- [x] They are gone, unless a store has saved them
:::explain
By default they live in the program's memory. For real conversations, give the chat memory a `ChatMemoryStore` backed by a
database.
:::
:::

:::step{type=deep-dive title="Go deeper: memory in production"}
**Token windows.** `TokenWindowChatMemory.withMaxTokens(2000, new OpenAiTokenCountEstimator("gpt-6-luna"))` bounds
the cost of every call directly.

**Summaries.** Some systems replace old messages with a short summary written by the model, keeping the gist of a long
conversation for a few tokens.

**Privacy.** A memory holds what passengers typed: names, plans, sometimes phone numbers. Decide how long to keep it,
who can read it, and delete it when a conversation ends. Chapter 25 adds guardrails for personal data.

**Tools and memory.** When Setu calls tools (chapter 19), the tool requests and results go into the memory too, so the
model can refer back to them.
:::

:::step{type=recap}
You can now:

- explain why models need an application-side memory, and how it is resent each call;
- add a `MessageWindowChatMemory` to an AI Service, and choose between message and token windows;
- keep a separate conversation per user with `@MemoryId` and a `ChatMemoryProvider`;
- explain persistence with a `ChatMemoryStore`, and the privacy duties memory brings.

Next, chapter 18: Setu as a real web API, with Spring Boot and the LangChain4j starter.

:::photo{src="/lesson-images/langchain4j/l4j-17-notes.webp" alt="Sketchnote, Chat memory (the history, resent with every call): A model remembers nothing between calls. A ChatMemory keeps the conversation and sends it again each time, one memory per passenger. The flow: New message, Add to memory, Send the whole window, Save the answer. What we found: Ravi and Asha asked the same, got their own answers; the system message counts as 1 of the 10; 13 messages in, the oldest 3 were evicted; no provider: all passengers share one history." ai="true"}
One page of notes for this chapter.
:::
:::
