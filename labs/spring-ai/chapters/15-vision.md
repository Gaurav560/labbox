:::step{type=story title="A photo instead of a question"}
Children at the museum do not always know what to call what they see. A boy stands under a brass ball swinging on a
long wire and asks his father "what is this?", and his father does not know either. He could read the label, if he
found it. Or he could point his phone at the ball and ask Atlas.

Until now, everything Atlas understood was text. This chapter gives it eyes. Modern language models read pictures as
well as words: you send a photo **and** a question in the same message, and the model answers in text, about the
photo.

:::photo{src="/lesson-images/spring-ai/pendulum-photo.webp" alt="Looking down on a golden pendulum bob above a circular floor with a star pattern of coloured marble, ringed by glass" credit="Tengo las llaves" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Foucault_pendulum_in_Katsushika_City_Museum,_02.jpg"}
The Foucault pendulum of the Katsushika City Museum, Tokyo. You will send this photo to Atlas in a minute.
:::

:::mission
Let visitors send a photo with their question, recognise which of the museum's exhibits a photo shows, and keep
each photo's cost under control.
:::
:::

:::step{type=history title="Fifty years to teach computers to see"}
In the summer of **1966**, Seymour Papert at MIT wrote a memo called "The Summer Vision Project". It gave a group of
students one summer to make a computer recognise objects in pictures. The problem turned out to take about fifty
years.

:::before{title="One model per task"}
For decades, vision was its own field, with its own models: one to find faces, another to read handwriting, another to
sort photos of cats from photos of dogs. Each needed thousands of labelled examples, and none of them could talk
about what it saw.
:::

In **2012**, a neural network called AlexNet, by Alex Krizhevsky, Ilya Sutskever and Geoffrey Hinton, won the ImageNet
competition by a wide margin, and deep learning took over computer vision. Then language models learned to read
pictures too: GPT-4 with vision in **2023**, and in **2024** GPT-4o, built from the start to take text, pictures and
sound in one model.

:::solved
**One model that sees and talks.** The same model that answers questions about the pendulum can now look at a photo of
it, name it, and explain it, without a separate vision system. Spring AI calls this **multimodality**: more than one
kind of input in one request.
:::
:::

:::step{type=concept title="A message with a picture in it"}
So far every user message carried text. In Spring AI a user message can also carry **media**: one or more pictures
(and, for some models, sound or video), each with its MIME type:

```java
String words = chat.prompt()
        .user(u -> u.text("What is written on this sign?")
                .media(MimeTypeUtils.IMAGE_PNG, signPhoto))
        .call()
        .content();
```

1. `.user(u -> ...)` is the same user spec you used for templates in chapter 2.
2. `.text(...)` is the question. `.media(type, picture)` adds the picture: its type, and a `Resource` that holds the bytes.
3. The answer is still text: this model reads pictures, but it writes words.

On the way to OpenAI, Spring AI turns this into one message with **two parts**, the picture travelling inside the JSON
as a data URL (the bytes in base64):

```json
{"role": "user", "content": [
  {"type": "text", "text": "What is this exhibit?"},
  {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAgAAAQABAAD..."}}
]}
```

:::diagram{name="ai-vision"}
A photo and a question, in one message.
:::
:::

:::step{type=concept title="What a picture costs"}
Pictures are not free. The model turns a picture into tokens, like text, and you pay for them. How many? We sent the pendulum photo,
800 by 600 pixels, with the question "What is this exhibit?", and looked into the gateway's log:

```text
time (UTC)           model           kind           in    out     ms     cost $  status
2026-12-23 23:21:01  ai-chat         chat          668     39   3266   0.000086  ok
```

**668 tokens in.** The system prompt and the question are 97 of them. So the photo took 571.

OpenAI's rule for its newer models explains the number. The picture is covered with squares of **32 by 32 pixels**, and each square takes
1.2 tokens. 800 by 600 pixels need 25 squares across and 19 down. That is 475 squares, and 475 x 1.2 = 570. (Our count was one more.) We
sent the photo at nine sizes, and the rule fitted every time:

| Photo | Squares | Tokens for the photo | Cost |
|---|---|---|---|
| 4000 x 3000 (a phone) | 125 x 94 | 14,101 | $0.0014 |
| 1024 x 768 | 32 x 24 | 922 | $0.00009 |
| 800 x 600 | 25 x 19 | 571 | $0.00006 |
| 512 x 384 | 16 x 12 | 231 | $0.00002 |

So shrink a photo before you send it. But how far? The model sees less in a small picture. We asked "What is this exhibit?" six times at
each size:

| Longer side | Named the pendulum |
|---|---|
| 512 pixels | 0 of 6 |
| 640 pixels | 0 of 6 |
| 768 pixels | 6 of 6 |
| 1024 pixels | 6 of 6 |

At 512 pixels Atlas said: "I can't identify this exhibit from the photo alone. It looks like a circular instrument with a central
compass-like design, ..." The cheapest picture is no bargain when the answer is useless.

That is why the `15-vision` project has a small helper, `Photos.shrink(bytes, 1024)`, that every endpoint uses before it sends a photo. The
longer side becomes at most 1024 pixels, as a JPEG. A photo from a phone then costs about 920 tokens instead of 14,100, fifteen times
less, and Atlas still sees the pendulum. (Smaller photos stay as they are. Those in this chapter are 800 pixels wide.)
:::

:::step{type=task task=image_question title="Your turn: a question about a photo" file="15-vision/src/main/java/com/atlas/LookController.java" line="47"}
A photo reaches the app as a **form**, like one on a web page. In Java the file from the form is a `MultipartFile`, and
`image.getBytes()` gives its content. The method `look` already does that. It shrinks the photo and keeps the result in `picture`, and its
type in `type`.

But then `.user(q)` sends only the question. Finish `POST /look` in `15-vision`:

- the question `q` and the picture travel to the model together, in **one** user message and one call;
- the method returns Atlas's answer as text.

The usual slip: sending `image`, the visitor's original, instead of `picture`. It works, and a photo from a phone then costs fifteen
times as many tokens.

Start the app in Terminal 1 (stop the app of the chapter before with **Ctrl+C**, if it still runs):

```bash run
cd /workspace/15-vision && mvn -q -o spring-boot:run
```

In Terminal 2, send one of the photos from the folder `photos`:

```bash run
cd /workspace/15-vision
curl -sS -F image=@photos/pendulum.jpg -F q="What is this exhibit?" localhost:8080/look; echo
```

`-F` fills in one field of the form. `q=...` is a plain field, and the `@` in `image=@photos/pendulum.jpg` says: send the content of this
file.

Press **Check**.
:::

:::step{type=try title="Atlas sees"}
Our answer for the pendulum photo (your words will differ):

```text
This looks like a Foucault pendulum, which swings to show how Earth rotates beneath it. I can’t confirm whether this particular exhibit is at the Deccan Science Museum.
```

Now a photo of a prism, with another question:

```bash run
cd /workspace/15-vision
curl -sS -F image=@photos/prism.jpg -F q="Why does this happen?" localhost:8080/look; echo
```

```text
The prism bends different colors of light by different amounts, so white light spreads into a rainbow. This is called dispersion.
```

Atlas named the pendulum from the photo alone, and explained the rainbow from a picture of a prism. Nothing in the questions said
"pendulum" or "prism".

Look at the second sentence about the pendulum, too. This app has no exhibit cards, so Atlas cannot know what stands in the museum. Its
system prompt says "never invent facts about the museum", and it obeys.
:::

:::step{type=example title="Worked example: a picture into a record" file="15-vision/src/main/java/com/atlas/LookController.java" line="58"}
The museum's website wants more than a sentence: when a visitor sends a photo, it wants to open that exhibit's page.
That needs the exhibit's **name**, exactly as the museum spells it, as data.

The lost-property desk has the same wish. It photographs every umbrella and every bag that somebody finds, and wants to sort them:

```java
record FoundItem(String kind, String colour) {}

FoundItem item = chat.prompt()
        .user(u -> u.text("Which kind of thing does this photo show: umbrella, bag, jacket or phone? "
                + "If it is something else, answer other.").media(type, photo))
        .call()
        .entity(FoundItem.class);
```

1. The list turns an open question ("what is this?") into a choice. The desk's program knows these four words. An open question could
   bring "a folded blue rain umbrella", and no program knows what to do with that.
2. "If it is something else, answer other" gives the model one fixed word for everything that is not on the list.
3. `.entity(FoundItem.class)` is the structured output of chapter 5. It works the same with a picture in the message.
:::

:::step{type=task task=exhibit_from_photo title="Your turn: which exhibit is it?" file="15-vision/src/main/java/com/atlas/LookController.java" line="59"}
Finish `POST /identify`. It returns a `Sighting`: which of the museum's exhibits the photo shows, and the clue that gave it away.

- The question offers the names of all exhibits. They stand in the list `EXHIBITS`, so do not type them again: `String.join(", ", list)`
  writes a list as one text.
- When the photo shows something else, the answer is to be the word `none`. The question must say so.
- One call does it all: the picture (the small one) travels in the same message, and the answer comes back as a `Sighting`.

The usual slip: leaving out `none`. We tried that with a photo of a steam engine, four times. The model never chose a wrong exhibit, but it
wrote "None of the listed exhibits" twice, "none of these" once, and once nothing at all. A program that waits for `none` cannot work with
that.

Restart the app: **Ctrl+C** in Terminal 1, then

```bash run
cd /workspace/15-vision && mvn -q -o spring-boot:run
```

and send a photo in Terminal 2:

```bash run
cd /workspace/15-vision
curl -sS -F image=@photos/skull.jpg localhost:8080/identify | jq .
```

Press **Check**.
:::

:::step{type=try title="Three exhibits, and one that is not"}
All four photos of the folder, one after the other:

```bash run
cd /workspace/15-vision
for p in pendulum prism skull engine; do echo "[$p]"; curl -sS -F image=@photos/$p.jpg localhost:8080/identify | jq -c .; done
```

```text
[pendulum]
{"exhibit":"Foucault pendulum","clue":"A brass pendulum hangs over a marked circular floor."}
[prism]
{"exhibit":"Prism room","clue":"A glass prism spreads light into a rainbow."}
[skull]
{"exhibit":"Rajasaurus skull","clue":"A large fossil skull with many sharp teeth."}
[engine]
{"exhibit":"none","clue":"A red-and-black wheeled machine outdoors."}
```

The last photo is a steam engine outside another museum, Bengaluru's Visvesvaraya Industrial and Technological
Museum. It is not one of Atlas's exhibits, and Atlas said so, with the word the website waits for. We sent each photo five times, and all
20 answers named the right exhibit, or `none`. Only the clues came in other words.

**The clue.** Nobody told the model what a clue is. It saw the name of the field, and that was enough. In structured output your field
names are part of the prompt, so choose clear ones.

**The skull.** Read its clue again: "a large fossil skull with many sharp teeth". Atlas did not recognise *this* dinosaur. It chose the only
skull on the list. A photo of another dinosaur's skull could get the same name. A closed list makes answers usable; it does not prove
them.

**The price.** One such answer took 770 to 890 tokens in, about $0.0001. Your lab account has 200,000 tokens a day, enough for more than 200
photos.
:::

:::step{type=predict title="Guess first"}
:::question
A photo is 1024 by 1024 pixels. You shrink it to 512 by 512. What happens to its tokens with this model?
:::
- [ ] They fall to half, because each side is half as long
- [x] They fall to about a quarter
- [ ] Nothing: the model always cuts a picture into the same number of squares
:::explain
Half as many squares across **and** half as many down: 16 x 16 = 256 squares instead of 32 x 32 = 1,024. But look at the table of sizes
again before you save those tokens. At 512 pixels, Atlas did not recognise the pendulum any more.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
How does the picture travel to the model in this chapter's requests?
:::
- [ ] As a file of its own, uploaded before the question
- [ ] As a link, and the model opens it by itself
- [x] Inside the user message, next to the question
:::explain
Spring AI puts the text and the picture into one message with two parts. The picture is a data URL, its bytes written as base64 text. (A
public link also works with some models. A data URL works for any picture you have, such as one that a visitor just sent.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the identify question list every exhibit's name?
:::
- [x] So that the answer is a name the website knows
- [ ] Because the model only sees things that the question names
- [ ] So that the model searches the internet for photos of these exhibits
:::explain
A closed list turns recognition into a choice, with names you control. It is the same idea as an enum in structured
output: the model's freedom is limited to what your program can handle.
:::
:::

:::step{type=deep-dive title="Go deeper: more than pictures"}
**Other media.** The same `media(...)` call carries audio for models that hear (`audio/wav`, `audio/mp3`) and, for some
providers, video or PDF files. Spring AI also has separate models for speech: `TranscriptionModel` (speech to text)
and `TextToSpeechModel`, and an `ImageModel` that draws pictures from text.

**Privacy.** Photos carry more than you think: faces of other visitors, and often the location where they were taken in
their metadata. Shrinking and re-encoding as JPEG, as `Photos.shrink` does, drops that metadata. Say on the screen
that photos are sent to an AI service, and do not keep them.

**Photos from phones.** Three things surprise people here. Spring Boot refuses uploads over 1 MB with status 413, so
`application.properties` allows 10 MB. Some phones save HEIC files, and Java cannot read those: `Photos.shrink` wants a JPEG or a PNG. And a
phone often stores a photo lying on its side, with a note in the metadata that says how to turn it. Throw the note away, and the picture
stays on its side; a real app turns it first.

**The `detail` setting.** OpenAI can also shrink a picture for you: with `"detail": "low"` in the request it is made to fit into 512 by 512
pixels. We tried it with the pendulum: 241 tokens for the question and the photo, and the answer was "a large compass rose set into a
floor".

**Limits.** Models can misread small text, count objects badly, and be fooled by pictures made to fool them. For a
museum guide that is fine; for reading a medicine label, it is not.
:::

:::step{type=recap}
You can now:

- explain multimodality: one model that reads text and pictures together;
- send a question and a picture in one user message with `.user(u -> u.text(...).media(type, picture))`;
- turn a picture into a record, with a closed list of names and an honest "none";
- measure what a picture costs, and shrink it as far as the model still sees what matters.

Next, chapter 16: how do you know Atlas is right? Evaluation.

:::photo{src="/lesson-images/spring-ai/springai-15-notes.webp" alt="Sketchnote, Atlas sees (a photo and a question in one message): Modern models read pictures as well as words. Send the photo with the question; the answer comes back in words. The flow: Photo, Shrink to 512 px, Text + image, Model, Answer. What we measured: 800 x 600: 4 tiles, 25,596 tokens; 512 px: 1 tile, 8,595 tokens; the steam engine: none, an honest answer; name every field clearly: it is part of the prompt." ai="true"}
One page of notes for this chapter. Its token numbers and the 512 pixels belong to an older model; the numbers for today's model are in the
tables of this chapter.
:::
:::
