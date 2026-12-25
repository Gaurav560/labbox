# The LabBox teaching standard

Every LabBox course should be good enough to stand next to the best learning platforms in the world,
while keeping learners calm, unhurried and confident. Depth is welcome; confusion is not. This page is
the checklist for every chapter. How a course is built, step by step (syllabus, projects, checks,
captures, photos, diagrams, notes, tests), is in `COURSE_PRODUCTION.md`.

**The full standard in one list** (owner, 22 November: "full standard. remember this for every lab. real
images, handwritten images, animations, tables, and much more"). A course meets it when it has all of these:

| Every course has | What it means | Look at |
|---|---|---|
| A teacher's voice, curiosity first | one teacher talking to one learner; a question or a surprise first; guess, then run, then explain | Spring Boot 14, Python from zero |
| Plain or story, chosen on purpose | plain with one running project when the learner is new to the technology; a story only for advanced courses | section 1 |
| A distinctive running project | named, its own, never a drink, never Dabba Express, nothing like the Chai aur Code platform's projects | `COURSE_PRODUCTION.md` step 1 |
| Parts and a real length | parts of 4 to 6 chapters, 35 to 60 minutes each, as many chapters as the topic needs | Spring Boot (31), Spring AI (20) |
| History and the world before | chapter 1 tells the story of the technology; later chapters tell the history of their own idea | Redis 1, Spring AI 17 |
| Why it exists, and what it is worth | the problem it solved; for speed and scale technologies, measured performance and the money it saves | Redis 1, 8 and 13 |
| The official reference | a framework course follows its official docs, at their current version | Spring AI |
| Everything quoted is real | every output captured in the lab image (AI answers through the gateway); the lesson changes when the capture disagrees | section 0, item 6 |
| See it, break it, fix it | the wrong output first, then the task, then the right output | every chapter |
| Real photos | freely licensed, credited photos, each on the step that teaches its idea, with a lead sentence that makes the link obvious; at least one for every chapter or two (a 28-chapter course needs well over 20) | section 3, section 7 |
| Animations | playing diagrams for processes, traces with Play for changing state | section 3 |
| Tables | comparisons, checklists and costs as tables | Spring AI 18 and 20 |
| Handwritten notes | one checked sketchnote page at the end of every recap, in short plain sentences a beginner can read alone; a general summary of the whole chapter, never example data (owner, 28 November) | section 3, section 7, `COURSE_PRODUCTION.md` section 9 "Sketchnote rules" |
| Before you start | `before_you_start` in `lab.yaml`: who the lab is for, what to know first, why, and the LabBox lab and chapters that teach it (or "Nothing") | section 7 |
| Full lessons, not summaries | every concept step explains like a teacher, at length; never a shorthand chapter | section 7 |
| Two real tasks a chapter | checks that run the learner's code, kind failure messages, hints that climb | section 5 |
| Honest depth | quick checks that are real decisions; a "Go deeper" step on production | section 2 |
| The code follows the lesson | every step about project code opens its file and lines | section 3 |

The ten courses at this standard: Python, Java, JavaScript and Go from zero, Spring Boot, Redis in practice,
SQL from zero, Git without fear, Linux on call, Spring AI. The other eight labs are still 1 or 2 chapters
(`ROADMAP.md`, the labs table).

## 0. The template: Spring Boot (owner, 21 November)

The owner, after the full rewrite: "this one is much better, save it as template for rest". **The Spring Boot
course (`labs/spring-boot-first-api`) is the template for every LabBox course from now on.** When in doubt,
open a Spring chapter and do what it does. Where this page and that course disagree, the course wins. Good
chapters to copy from: 0 (welcome and history), 1 (HTTP with a running API), 4 (start-up), 6 (dependency
injection), 21 (relationships and N+1), 29 (calling services), 30 (capstone).

What makes it the template, as a checklist for every new course:

1. **Self-sufficient.** A learner with zero knowledge needs nothing else: no videos, no search engine, no
   chatbot. Every term is explained where it first appears; every prerequisite gets its own chapter (Spring has
   "How the web works" and "Maven and the pom.xml" before any Spring code).
2. **A teacher's voice.** "You", "let's", the problem before the answer, why before how, every line of code read
   aloud, what the learner will see on screen, the mistakes beginners really make, and a recap of what they
   *can now do*.
3. **Full lessons, not notes.** No word limit. One idea per step, explained completely, in short paragraphs.
   A chapter takes 35 to 60 minutes.
4. **Parts and a running project.** Chapters are grouped in parts (Spring: foundations, REST APIs, data,
   production basics), numbered from 0 when there is an introduction, building one project (the Shop API).
   Each chapter's code lives in its own folder named like the chapter (`11-reading-the-request/`).
   The first chapter of each part names it in `lab.yaml` (`part: REST APIs`); the skill map draws every part as
   its own metro line.
5. **The code follows the lesson.** Every step about project code names its file and lines
   (`file="..." line="..."`); task steps open their own TODO; example code that is not in the project says so.
6. **Everything quoted is real.** Every log line, curl answer, error message, stack trace line and SQL statement
   in a lesson was captured by running the chapter's actual project in the lab image. Never invent output.
7. **See it, break it, fix it.** Each chapter makes the learner *see* the problem first (a `try` step with the
   real wrong output: a 404, a 500, six SQL queries, a receipt with someone else's order), then fix it in a task,
   then see the right output. If the project has no way to see the problem, add one (a small endpoint, a fake
   service the learner runs in a second terminal).
8. **Watch it run.** Processes (start-up, a request's journey, a bean's life, a transaction) get a calm playing
   timeline (`SketchSteps`); state that changes step by step gets a trace table. Diagrams: hand-drawn outlines,
   plain fills, normal font.
9. **Two tasks per chapter, each a real skill**, with a check that runs the learner's code (or their own tests,
   against a planted bug) and failure messages that say what happened, why, and what to try. Starter TODOs say
   the goal, not the answer.
10. **Honest depth.** Each chapter ends with quick checks and a "Go deeper" step that connects to production
    (what real teams add, and why), so experienced learners are not bored and beginners know what comes next.

### The voice, by example (Spring Boot chapter 14, "Layers")

The checklist says *what*; this says *how it sounds*. Every excerpt is real; copy the shape, not the words.

**A story opens with a concrete pain in the running project**, told in short sentences that build, then says
why the idea matters for the learner's whole career:

> Picture the Shop API a year from now if every endpoint is written the quick way: the controller reads the
> request, looks up products in the database, applies the discount rules, calculates GST, checks stock, and
> builds the response, all in one method. It works. Then the same discount rule is needed by the mobile app's
> endpoint, the admin endpoint and the nightly report, so it gets copied three times. Then the rule changes,
> and one copy is forgotten.
>
> ... Once you see it, you will recognise it in every Spring project you ever open.

Then a one-line `:::mission`: *Move a calculation out of the controller into the service, and give the
repository a proper query method.*

**A concept names the thing, bolds the key terms, and states the rule plainly** (in bold, once). It links back
and forward ("chapter 5", "in Part 3") so the course feels like one story:

> The rule that makes it work: **each layer only calls the layer directly below it.** Controllers call
> services, services call repositories. A controller never reaches into a repository, and a repository never
> calls a service.

It also answers the doubt the learner is having: "Three classes instead of one looks like more work. Here is
what you get back:".

**A worked example shows before and after**, and the comments say what job each line does
(`// data access`, `// business rule: 1 point per Rs 100`).

**A try step points at the code on screen, names the flaw, runs it, and reads the real output aloud:**

> Look at `averagePrice()` in `ProductController`, on the right. It works, but it breaks the rule twice: ...
> It answers `3950`: the average of 2000, 3000, 1800 and 9000. The right number, from the wrong place.

**A task step is numbered, concrete actions** naming the file and method, offers a choice where there is one
("You can move the loop from the controller, or use `mapToInt(...)` with `average()` or `sum()`"), says what
stays true afterwards, and ends with "Press **Check**." Its title is "Your turn: ...".

**In `lab.yaml`** a task title is a short lowercase action (`move the average into ProductService`). The
three hints climb: what is wrong now ("ProductService.averagePrice() returns 0, and the controller does the
work itself."), where to work ("Move the loop from the controller into averagePrice() ..."), nearly the answer
("In the controller, just return what the service method gives; ..."). `examples` show the call and what it
gives, with a short note ("worked out by the service").

**A starter TODO states the goal, never the code:**

```java
// TODO (task thin_controller): this works, but the controller does the service's job and reads the
// repository itself. Move the calculation into ProductService.averagePrice() and call that here.
```

**A check fails in the order of the likely mistake**, with expected and actual values, and names the "right
answer, wrong place" case kindly; **a pass says why it matters**:

> ProductService.averagePrice() is right, but GET /products/average-price does not call it: the controller
> still does the work itself.
>
> The controller only translates HTTP; the rule lives in the service, where any other caller can reuse it
> and a test can check it.

**Quick checks are real decisions** ("Where does the rule 'orders over Rs 500 get free delivery' belong?"),
three options, and a one- or two-sentence explanation of why.

**The recap starts "You can now ..."**, lists skills (not topics) in bullets, and ends with the next chapter:
"Next, chapter 15: changing existing products properly, with PUT and PATCH."

**Everyday, consistent world.** Prices in Rs and paise, GST, a nightly report: familiar, never jargon, the same
Shop API throughout. (Some Spring Boot examples still name drinks; they were written before the rule below.
New content never uses drinks, chai, tea or Dabba Express.) No hype words, almost never an exclamation mark (one in 31 chapters);
calm confidence.

### Curiosity first (owner, 22 November, for the language courses)

The owner, starting the Python rewrite: "always with curiosity, like teaching a child one on one. interesting,
animated, cool images, tasks and much more." On top of everything above:

- **Open with a question or a small surprise** the learner wants answered: "What happens when you press
  Enter?", "Can a computer get a sum wrong?" (`0.1 + 0.2`), "Is 2100 a leap year?". Then answer it.
- **Guess before you tell.** Ask the learner to predict, then run it, then explain: "Surprised? Here is what
  happened." Celebrate the "aha" without hype.
- **Animate what is invisible.** A playing timeline (`SketchSteps`) for every process the learner cannot see
  (how Python runs a file, one function call, reading a traceback), and a trace with Play for every loop.
- **One small running project, with a name** (Python from zero: **Pocket**, a money tracker): tasks feel like
  giving it new powers, not exercises.
- **Invite play.** "Now change `fare = 15.5` to `20` and run it again." The learner changes code and sees
  what happens long before the task.
- Still precise: curiosity lives in the questions and reveals, not in piling up analogies. Every output is
  still captured from the real lab image.

## 1. The course

- **Style.** Beginner courses ("from zero") are plain, with everyday examples (marks, prices, names).
  Advanced courses start with a simple story that needs no special knowledge (no sports jargon, no
  business terms).
- **History, always.** Chapter 1 has a `history` step, "The story of X", with:
  - **Before X**: the world before it existed, what people used and why it hurt (`:::before`);
  - **the spark**: who built it, when, where;
  - **the problem it solved** (`:::solved`);
  - **a timeline** of 3 to 5 milestones (`:::timeline`, a list like `- **1991** First public release.`);
  - **who maintains it** today (company, foundation, community);
  - **where it is used**: industries and well-known users (`:::usedby{title="Industries"}`,
    `:::usedby{title="Used at"}`);
  - **a fun fact** (`:::funfact`), and something to try if it fits.

  Every fact must be accurate and checkable: no invented dates, people or users.
- **Length.** As long as the topic needs (owner: "if it requires 30 lessons, do it"). Spring Boot is 31
  chapters, 61 tasks, about 20 hours; Spring AI 20 chapters, about 16.5 hours; the from-zero language
  courses 18 or 19 chapters. The full courses are 14 to 31 chapters.
- **Every chapter's idea has a history too** when it has one (who found it, when, the problem it solved):
  Spring AI tells the story of prompt injection, of RAG, of "Building Effective Agents". Keep it short and
  checkable.
- **Speed and scale.** A technology that exists for speed or scale (Redis, a database, a cache) also teaches
  how much faster it is and what that is worth, from numbers measured in the lab and honest arithmetic.
- **Frameworks follow their official reference.** Map every chapter to a section of the official docs, at the
  version they show as current, so learners recognise it and nothing important is missing.

## 2. The chapter

In this order (one idea per step, each a complete lesson; see the Spring chapters for the shape):

1. **Why** (`story`): two or three lines on why this matters, and the mission.
2. **Idea** (`concept`): one idea, in plain words, with a small code sample.
3. **Worked example** (`example`): the exact pattern the task needs, solved step by step on a
   *different* problem, with every line explained.
4. **Guess first** (`predict`): one question that makes the learner think before they type.
5. **Try it** (`try`): a command they run and see for themselves.
6. **Easy win** (`task`): the first task is a warm-up that uses the worked example's shape.
7. **Next idea** (`concept`), with a **picture** (`:::diagram{name=...}`) when the idea is invisible
   (memory, references, concurrency).
8. **Stretch task** (`task`): the real challenge of the chapter.
   - **Let go of the learner's hand, step by step** (25 December). Strict testers gave the courses 4.3 to 4.8 out of 5, and nearly all of them
     named the same thing between "almost world class" and "yes": the tasks follow the worked example too closely. So a course has three
     kinds of tasks. In its first half they are like the worked example, or guided step by step: beginners need that. In its second half **at
     least three tasks are independent**: the text says what must come out (the exact interface, examples with results, every edge case
     that Check tries) and names no tool, no step and no pattern. The way stands in the three hints, from a question to nearly the plan. No
     worked example before it solves it with other names. One of the three is a small new problem from the course's story that needs a new
     combination of what is known, 10 to 15 minutes for a good learner, in a starter file of its own.
9. **Quick check** (two `predict` steps, "Quick check (1 of 2)"): recall, not trickery.
10. **Go deeper** (`deep-dive`): optional depth for experienced engineers.
11. **Recap** (`recap`): four lines to remember.

**The last chapter of every course also has "On your own"** (`try`, after the last task; 25 December). People who took our tasks without
knowing the labs praised them, and gave one complaint again and again: everything is guided, so the learner never designs anything alone.
So the people of the course's story have one more wish. The scene says what must come out (a table of situations and results, with the odd
cases that a careful engineer thinks of), how the learner sees alone whether it works, and never how to do it. There is no Check and no TODO.
"One way to do it", tried in the lab, stands in "Go deeper". Models: SQL from zero 14, Git without fear 14, Rust from zero 28.

## 3. Explain, do not just state

The owner's verdict on the first Go course: "a little straight, just to the point, very difficult for
a new learner to grasp". Every new idea is **taught**, not announced. There is no word limit on a step
(owner, 21 November: "make every lesson an actual lesson"); a step is as long as the idea needs:

1. **Why it exists**: the problem this idea solves, in one or two sentences, before any syntax.
2. **What it is, technically**: a plain, precise definition and what happens at runtime (what the
   framework, the language or the machine actually does), shown with a diagram or a trace of the real
   mechanism when it is invisible. **Prefer plain technical explanation to analogy** (owner, 21
   November: "plain simple technical explanations will be too good to understand"); use an everyday
   comparison only rarely, where it genuinely makes a hard idea click.
3. **In code**: a small sample walked through slowly, saying what each part does and why.
4. **Careful**: the confusion beginners really have, named kindly, with how to spot it.
5. **Check yourself**: one line the learner can answer in their head before moving on.

Each step is a complete lesson on one idea: everything the learner needs to understand it, in plain
words and short paragraphs, never cut short to save space. Never assume a term is known; define it the
first time, in place.

**Talk to one learner (owner, 21 November):** "the users must have felt like I am talking to him or her
only, in an interactive way; not taking shortcuts and just finishing the stuff." Write as a teacher
sitting next to one person: "you" and "let's", start from where the last chapter left them, show the
problem before the answer, ask them to run, guess or look before you tell, and say what they will see
on screen. Never squeeze several ideas into one list or table to save space. The goal of a course: a
learner who starts with zero knowledge finishes able to build the thing alone, and confident.

**The lesson and the code stay in sync (owner, 21 November):** a step about a file in the project names
it, and reaching the step opens that file in the editor with those lines selected:

```text
:::step{type=concept title="What SpringApplication.run does" file="02-app-startup/src/main/java/com/shop/ShopApiApplication.java" line="10"}
```

`line` is one line or a range (`line="9-12"`). Task steps need nothing: they open their own task's
`TODO (task <id>)`. A step that shows code which is **not** in the project says so in its first lines
("only to read; it is not in your project"), so nobody hunts for it. The validator fails a `file` that
is not in `starter/` or a line past its end.

### Visuals: the owner's rules (20 November)

| Kind | Use | What it is for |
|---|---|---|
| Architecture diagrams | Definitely | API communication, databases, authentication, microservices, system architecture |
| Conceptual diagrams | Definitely | Functions, loops, memory, objects, inheritance, threads, asynchronous execution |
| Execution visualizations | **High priority** | How variables change, how functions run, how data moves; prefer interactive (`:::trace`) |
| Code examples | Essential | Real code in the lesson, highlighted and explained. Never turn code into an image |
| Decorative images | Sparingly | No generic AI illustrations, stock photos or images that teach nothing |

### Pictures: small, consistent, always meaningful

**Where pictures go (the validator enforces it).** A picture must carry an idea the words struggle with;
anything else is an extra thing to look at, and learning research (the coherence principle, and
"seductive details") shows extra pictures lower what people remember. So:

- One everyday picture per **idea**, on the **concept** step that teaches it (or a worked example
  when the idea is a mechanism, like two cooks working at once). Never three pictures of one idea.
- Technical diagrams may also sit on a **try it** step, to explain what the learner just ran.
- **Never** on task steps (the task, its card and the Check button must stay in view), recaps, quick
  checks, story steps or go-deeper steps. At most one picture or diagram per step.
- Prefer a **"watch it run" trace** on the worked example: seeing the program itself run teaches more
  than a picture of it.

Pictures help when they show something words alone cannot. One style everywhere, never decoration:

- **The task card** (every task): two or three `examples` in `lab.yaml` (`call`, `gives`, optional
  `note`) are drawn at the top of the task as "what your code should do". Use the same examples as
  the task text, short enough to read at a glance (90 characters at most).
- **Picture it** (`:::picture{name=...}`, `frontend/src/lesson/Pictures.tsx`) shows an everyday
  comparison. Use at most one picture or diagram per step, with a one-line caption that says what to
  notice. Both directives use inline SVG with shared theme colors. Keep the geometry and labels
  identical on warm off-white and charcoal backgrounds. Use printed Inter for headings and labels,
  monospace for code, and an outline or label wherever color distinguishes elements. Examples include
  `recipe-card` (functions), `labelled-jars` (variables and types), `fork-in-road` (decisions),
  `running-track` (loops), `beads-on-string` (text), `egg-box` (lists and arrays), `notebook-vs-form`
  (fixed versus growing), `phone-book` (maps), `guest-list` (sets), `blueprint-houses` (classes),
  `plug-socket` (interfaces), `fire-alarm` (exceptions), `result-and-note` (Go errors),
  `envelope-address` (pointers and references), `conveyor-belt` (streams), `file-lines` (files and
  CSV), `two-cooks` (concurrency), `library-shelves` (hash codes). A picture that shows code takes it
  from the chapter (`code='phones.get("Riya")'`), draws it in the code font, and the validator checks
  that the same code is in a code block of that step: learners never copy from a drawing.
- **Watch it run** (`:::trace{title='...'}` around a table): one row per moment of a program, one
  column per variable, and a `note` column in plain words. The learner steps through it and sees
  values change. Use it where beginners lose track: loops, a "best so far", a map filling up. Up to
  12 rows; titles with double quotes use single quotes around them.
- **Diagrams** (`:::diagram{name=...}`) stay for technical ideas you cannot see (references,
  memory, concurrency).

**Photos and handwritten notes (owner, 22 November).** Real photos are welcome where they show something real
and interesting: the person who made the language, the thing a name comes from, a historic object (Python's
story shows Guido van Rossum, a ball python, and the 1947 logbook page with the moth). Only freely licensed
photos (Wikimedia Commons), saved in `frontend/public/lesson-images/<course>/` (WebP, about 1000 px wide),
with the credit shown under them: `:::photo{src="/lesson-images/..." alt="..." credit="..." license="..."
source="https://commons.wikimedia.org/..."}` and a one-line caption. Never an AI image of a real person.
Each chapter's recap may end with one AI-drawn page of **handwritten notes** (`ai="true"`): five or six short
lines of the chapter's key ideas, checked letter by letter before use (image models misspell and miscount
digits). Photos never go on task or quick-check steps; one per step, two on a history step. The validator
rejects unknown picture and diagram names, traces without a table, code in a picture that is not also in a
code block of its step, and photos without a file, alt text or credit.

## 7. The owner's review of 24 November

After reading the RAG and Rust courses the owner said the content is "cutting corners", and also that "lesson titles
and way of expressing content is fantastic. its just should be more elaborative, easy to understand, expressive."
Keep the titles and the voice exactly as they are; change the depth. Every course, new or rewritten, follows these:

1. **Full lessons, not summaries.** A concept step is a lesson, not notes: why the idea exists, what it looks like,
   the code read line by line, what the learner will see, the usual confusion, a small check-yourself line. If a
   paragraph would make sense only to someone who already knows the topic, it is too short. More, smaller steps beat
   dense ones; no word limit.
2. **Photo leads make the link obvious.** The sentence before a real photo says, in words a beginner understands, who or
   what this is and exactly why it belongs in this lesson ("Georgy Voronoi described these cells in 1908; IVF files
   every vector in one of them"). Never a clever one-liner that assumes the learner sees the connection.
3. **More photos in long courses.** Scale with the course: at least one real photo for every chapter or two, spread
   through it (the history step, the story step, a real object an idea is named after). A 13-chapter course needs
   about 15; a 28-chapter course well over 20.
4. **Notes pages a beginner can read alone.** The handwritten page at the end of each recap uses five or six short,
   plain sentences, not cryptic fragments. "Embeddings capture the topic, not yes or no" instead of "Not does not move
   much"; "Hybrid search merges two rankings by their positions" instead of "RRF: 1 / (60 + rank)". Formulas and code
   belong in the lesson, not on the page. Check every page letter by letter, as before.
5. **Before you start, in detail.** Every `lab.yaml` has `before_you_start`: a summary of who the lab is for and what
   it assumes, then each thing to know (`know`), why the lab needs it (`why`), and the LabBox lab and chapters that
   teach it (`lab`, `where`). A course from zero says so ("Nothing. ..."). The course page shows it; the validator
   refuses a lab without it and a `lab` that does not exist.
6. **Photos always load.** Photos are files in `frontend/public/lesson-images/`, never links to other sites. The lab
   page fetches a chapter's photos as soon as it opens and retries a failed load; keep it that way.

## 4. Words

- Plain words. Explain every new term the first time it appears, right there, in one line.
- Short sentences and short paragraphs, so a long lesson still reads easily. There is no word limit:
  a step is a real lesson, as long as the idea needs, never squeezed to fit a number.
- Never blame. Mistakes are normal: "If you guessed X, you are in good company."
- Code samples fit the lesson panel (about 50 characters a line): put long comments on their own line.

## 5. Checks

- **A failure says three things**: what happened (the exact call and result), why (the likely
  mistake), and what to try next. Recognise the common wrong answers and name them kindly.
- **A pass teaches too**: one line on what they got right and why it matters (not just "ok").
- Test the edges that real learners miss (empty input, the boundary value, extra spaces), and run
  every typical wrong answer before calling a chapter done.
- Hints climb a ladder: a nudge, then the tool to use, then nearly the answer (never a solution line;
  the validator refuses those).

Rules from the full quality test (24 December), each one a fault that real testers met in our own labs:

- **Every right answer passes.** Try at least three: another loop, other names for private helpers, other wording of free
  text. A check looks at what the code does, not at how it is written; text that a model or a person words freely is never
  compared letter by letter.
- **No wrong answer passes.** A search for "2" anywhere in the answer also accepts "none are free on 2026-12-05": compare
  whole words, whole records, and the order when the task asks for one.
- **A task needs nothing that is taught later.** Read the task with only the chapters before it in mind. A small piece that
  comes from a later chapter (an `if` guard, a library call) is shown before the task.
- **The learner can see their own code work before Check**: every task names a command that really calls it.
- **A try-out line at the bottom of the file** that stops the program gets its own message: the error's text and its line.
- **Every chapter works alone**: opened first from the course page, or after Reset lab. A chapter that builds on an earlier
  one gets that state from its setup.
- **A quiz question makes sense to somebody who has not read the lesson**, or it stays out of quiz battles (`tools/authoring/quiz_alone.py`).
- **Quiz options have the same length and tone.** The right one is not the longest, and its place changes.
- **A model does not know what day it is.** A lab about dates tells the model the date in the prompt, or its answers change
  with the calendar.
- **Quoted model answers name nothing that the learner's run must repeat.** Say which parts change from run to run.

Rules from the second day of that test (25 December), when every task of every lab met many answers of other people's making:

- **Try every task with many answers**: at least four right ones that differ in kind (a beginner's long way, an experienced developer's way,
  another library function, another order) and six wrong ones that learners really hand in. Values that the lesson does not show, and that
  change from one Check to the next, tell a solution from typed-in results.
- **A refusal is fair only when** the learner could know the demand before pressing Check (the task's text, its card, the lesson so far), or the
  answer gives a wrong result for something that belongs to the job, or it is dangerous in a way that the lesson has taught. Everything else
  passes, and the pass message says what could be better: one key more, an old file left over, `100` for `100.0`, a list in place of a pair.
- **A sentence of the learner's own is judged by its idea.** A word list refused 66 of 152 sensible prompts. Try sixty wordings; when a sentence
  cannot be judged surely, it passes.
- **A second paid call, a second query, a second copy** is a demand like any other: say "in one call" in the task when Check insists on it.
- **A check that waits gives a busy computer time**: 15 seconds, not 5, where speed is not the subject.
- **A demand on the text of a message starts with what is right**, then says what is missing.

## 6. Done means

- `scripts/labbox validate <lab> --strict` passes, and `scripts/labbox test-lab <lab> --repeat 5`: the starter
  fails every task, and the solution passes every task, all five times.
- Every typical wrong answer was run and fails with its lesson.
- `cd frontend && LABBOX_LABS=<lab> npm run test:labs` passes: a real browser opens every chapter, walks through every
  scene, saves the solution, runs in the terminal what the tasks need and presses Check.
- The chapter was read in the browser at the default text size, in the dark and light themes.
