:::step{type=story title="A photo instead of a description"}
"There are white patches under my grape leaves. What is it?" is hard to answer in words, and members are farmers, not
plant scientists. Most of them carry a phone with a camera. Sending a photo is easier than describing one.

`gpt-6-luna`, the model behind Navin, reads images as well as text. In LangChain an image is one more **content block** (one
typed piece of a message: some text, an image, a file) inside a `HumanMessage`, next to the text. And combined with
chapter 13's structured output, a photo can come back as a checked report.

This chapter is also a lesson in responsibility. A wrong answer about a sick vine can cost a season's harvest. And this
model names the wrong disease for our photo, in careful words, every time we ask.

:::mission
Put a photo and a question into one message, then get a structured first-look report about a sick grape leaf, with
rules that keep Navin from recommending chemicals.
:::
:::

:::step{type=concept title="Content blocks: text and images in one message" file="14-images/leaf.py" line="22-24"}
Until now a message's content was a string. It can also be a **list of blocks**. A clerk who photographs the rate board at
the mandi would send this:

```python
HumanMessage(content=[
    {"type": "text", "text": "Which rates are on this board?"},
    {"type": "image", "base64": "iVBORw0KGgoAAAANSUhEUg...", "mime_type": "image/png"},
])
```

- Each block is a dictionary with a `type`. The text block holds its words under `text`.
- The image block holds the photo itself under `base64`, and its file format under `mime_type`. A **MIME type** is the
  standard name of a format: `image/png` for a PNG file, `image/jpeg` for a JPEG, which most phone cameras make.

These are LangChain's **standard content blocks**: the same shape for every provider. LangChain translates them. For OpenAI
the image becomes a data URL (`data:image/png;base64,...`) in an `image_url` part. An image block can also point to a `url`
instead of carrying the photo.

**Why base64?** A photo is made of bytes, and JSON can only carry text. Base64 writes any bytes with 64 harmless
characters (A to Z, a to z, 0 to 9, `+` and `/`). The text is about a third longer than the bytes:

```python
import base64

base64.b64encode(b"onion")            # b'b25pb24='   still bytes: note the b in front
base64.b64encode(b"onion").decode()   # 'b25pb24='    a text
```

`Path("photo.png").read_bytes()` gives you the bytes of a file.
:::

:::step{type=task task=image_message title="Your turn: a message with a photo" file="14-images/leaf.py" line="22-24"}
`image_message(question, image, mime_type)` puts only the question into its message. `image` holds the bytes of the photo,
and they are lost. Make it return one `HumanMessage` with both:

| Block | Must hold |
|---|---|
| first, the text | the question |
| second, the image | the photo as base64 text, and its format |

It must work for any photo. The check sends a JPEG and a PNG.

The usual slips:

- Forgetting `.decode()`. The photo then travels as `b'...'`, and no program can read that as an image.
- Writing `image/jpeg` into the block. The format of this photo is in `mime_type`.

See your message before you press Check. (The line cuts every value after 40 characters, because the photo is long.)

```bash run
cd /workspace/14-images && python -c 'from pathlib import Path; from leaf import image_message; [print({name: str(value)[:40] for name, value in block.items()}) for block in image_message("What is this?", Path("leaf.jpg").read_bytes()).content]'
```

```text
{'type': 'text', 'text': 'What is this?'}
{'type': 'image', 'base64': '/9j/4QCCRXhpZgAATU0AKgAAAAgABQEOAAIAAAAg', 'mime_type': 'image/jpeg'}
```

Press **Check**.
:::

:::step{type=history title="Models that can see, and a disease from overseas"}
:::before{title="Text only"}
Until 2023 the most widely used language models read only text (research models such as DeepMind's Flamingo, 2022,
could already talk about images). Image recognition was mostly a separate field, with separate models that could label
a picture but not talk about it.
:::

In **January 2021** OpenAI's **CLIP** learned to connect images and text from 400 million captioned pictures. In
**September 2023** GPT-4 gained vision. **GPT-4o**, released in **May 2024**, was one model trained on text, images and
audio together. Since then most large models read pictures as a matter of course, and so does Navin's.

The leaf in this chapter has its own history. Grape **downy mildew** (*Plasmopara viticola*) is native to North America
and reached French vineyards around **1878**, destroying harvests. In **1885** the botanist Pierre-Marie-Alexis
Millardet showed that a copper mixture, later called Bordeaux mixture, protected the vines. Diagnosing it still takes a
trained eye, which is the point of this chapter's rules.

:::solved
**Show, don't describe.** A member's photo carries details no description would. The model's reading of it is a first
look, and must be treated as one.
:::

:::timeline
- **1878** Downy mildew reaches French vineyards.
- **2021** CLIP: images and text in one model.
- **2024** GPT-4o: one model for text, images and audio.
:::

**Pierre-Marie-Alexis Millardet** (1838 to 1902) is the botanist who showed in 1885 that a copper mixture protected vines
from downy mildew.

:::photo{src="/lesson-images/langchain/alexis-millardet.webp" alt="A black and white portrait of Alexis Millardet, a bearded man in a dark coat" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AAlexis_Millardet.jpg"}
Alexis Millardet.
:::
:::

:::step{type=concept title="A report, with rules" file="14-images/leaf.py" line="9-19"}
`LeafReport` is a class like chapter 13's `Booking`, with four fields: crop, problem, confidence, and next step. And `RULES`
is a system message that sets limits on what Navin may say:

```text
You give a first look at a photo, never a diagnosis. Never recommend a chemical, a spray or a dose: the next step is
always to show the leaf to the co-op's agronomist, Mrs. Kulkarni.
```

(An **agronomist** is a trained expert for crops. Mrs. Kulkarni visits the members' farms and is in the office on Saturday
morning.)

Why such a strict rule? A model that has never seen this vineyard will still answer, and a member may act on what it says.
The rule does not make the model see better. It decides what the member does next. The step after the task compares the
answers with and without it.

A reader of forms takes a list of messages as well as a single text. The rate board of the mandi would be read like this:

```python
reader = model.with_structured_output(RateBoard)
reader.invoke([SystemMessage("Copy the numbers. Never guess one that you cannot read."), board_message])
```
:::

:::step{type=task task=leaf_report title="Your turn: the leaf report" file="14-images/leaf.py" line="27-30"}
`leaf_report(question, image)` makes a model, never asks it, and returns `None`. Make it return a `LeafReport` about the
photo:

- The model gets two messages: `RULES` as the system message, then your message with the question and the photo.
- It answers by filling in a `LeafReport`, and that object is what `leaf_report` returns.

The usual slip: leaving out `RULES`. The report then still looks fine, but the next step is whatever the model thinks of.

```bash run
cd /workspace/14-images && python main.py
```

Press **Check**.
:::

:::step{type=try title="Careful words, wrong disease"}
`leaf.jpg` is a real photo of grape **downy mildew**: the white, downy growth on the underside of a leaf (photo by Jerzy
Opioła, CC BY-SA 4.0; credit in `leaf-credit.txt`). A real run (your words will differ a little):

```text
$ python main.py
leaf.jpg: 47,208 bytes
crop        Grape
problem     The leaf has broad, pale gray-white patches that look powdery. This could be consistent with powdery mildew, but a photo alone cannot confirm the cause.
confidence  medium
next_step   Please show the leaf to the co-op's agronomist, Mrs. Kulkarni, for a closer assessment.
```

The crop is right, and the tone is careful. But the disease is wrong. **Powdery** mildew is another disease, caused by a
fungus. Downy mildew comes from a water mould, which is no true fungus, and the two need different treatment. This was not
bad luck. We asked for this report 15 times, 5 times with `RULES` and 10 times without, and the model said "powdery mildew"
15 times, each time with confidence "medium".

So what do the rules change? The next step. This line asks the same question without them:

```bash run
cd /workspace/14-images && python -c 'from pathlib import Path; from leaf import *; reader = init_chat_model("openai:ai-chat", temperature=0).with_structured_output(LeafReport); print(reader.invoke([image_message("These spots appeared on my grape leaves this week. What could it be?", Path("leaf.jpg").read_bytes())]).next_step)'
```

```text
Check nearby leaves and shoots for similar coating, especially on their upper surfaces. Remove badly affected leaves and improve airflow; avoid composting diseased material. If it is spreading, ask a local extension service or garden professional about grape-safe treatment options.
```

Sensible words, but for the wrong disease, and with a treatment to be found somewhere else. The co-op's own expert is not
mentioned, because the model does not know that she exists. With the rules, every one of our reports sent the member to
Mrs. Kulkarni. She will see at once which mildew it is.

That is the lesson of this chapter. Careful words are not a correct answer, and you cannot hear the difference. When a
mistake can cost a harvest, the answer has to end at a person who can tell.
:::

:::step{type=try title="What a photo costs"}
The gateway keeps a list of your calls, with the tokens that went in and out, the milliseconds and the cost:

```bash run
lab requests
```

These are the last lines of our list, the report with the rules and the one without:

```text
time (UTC)           model           kind           in    out     ms     cost $  status
2026-12-23 22:34:18  ai-chat         chat          425     79   1545   0.000082  ok
2026-12-23 22:34:23  ai-chat         chat          359    108   2064   0.000090  ok
```

**425 input tokens** for the report with the rules. The rules and the question are 88 of them, and the form to fill in, the
`LeafReport` schema, is 107.
The photo itself is **230 tokens**. OpenAI covers a photo with squares of 32 by 32 pixels, called **patches**, and counts 1.2
tokens for each. Our photo is 500 by 375 pixels, so 16 patches wide and 12 high: 192 patches, times 1.2.

That is cheap, about as much as chapter 9's facts card. But it grows with the size. We sent copies of the same photo in
other sizes, and measured:

| Photo | Patches | Tokens for the photo | Cost |
|---|---|---|---|
| 250 x 188 | 8 x 6 | 57 | $0.000006 |
| 500 x 375, ours | 16 x 12 | 230 | $0.000023 |
| 1,000 x 750 | 32 x 24 | 921 | $0.000092 |
| 2,000 x 1,500 | 63 x 47 | 3,553 | $0.00036 |
| 4,000 x 3,000, straight from a phone | 125 x 94 | 14,100 | $0.0014 |

A photo straight from a phone costs as much as four photos of 2,000 x 1,500: it would use 14,100 of your 200,000 tokens a day.
And nobody needs 4,000 pixels to see a white patch on a leaf. So make photos smaller before you send them.

There is a second way. Give the image block one more entry, `"extras": {"detail": "low"}`, and OpenAI makes the photo
smaller for you. With it, even the largest copy cost 230 tokens.
:::

:::step{type=predict title="Guess first"}
:::question
You send the lab's model the same photo at 2,000 pixels wide instead of 500. What happens to the photo's share of the cost?
:::
- [ ] Nothing: one photo costs the same at every size
- [x] It rises to about fifteen times as much
- [ ] It falls, because a sharper photo is easier to read
:::explain
Four times as wide and four times as high is sixteen times the area, so nearly sixteen times the patches: 3,553 tokens
instead of 230. Make a photo only as large as the question needs.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
How does an image travel inside a JSON request?
:::
- [ ] As a file, attached behind the JSON text
- [ ] As a second HTTP request, right after the first
- [x] As base64 text in a content block
:::explain
Base64 turns bytes into characters that JSON can carry, about a third longer. The other way is a block with a URL. Then the
provider downloads the picture itself.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does `RULES` forbid recommending chemicals?
:::
- [x] Advice to spray against the wrong disease can cost a farmer the harvest
- [ ] The model has not learned the names of any farm chemicals
- [ ] Answers without chemicals are shorter and use fewer tokens
:::explain
The model named the wrong disease in 15 of 15 reports. The rules cannot change what it sees, but they limit what a mistake
can cost: the decision belongs to the agronomist.
:::
:::

:::step{type=deep-dive title="Go deeper: images in production"}
**Privacy.** Photos can contain faces, documents and locations (in the file's metadata). Strip metadata before
sending, and keep only what the question needs.

**URLs instead of bytes.** For images that you use again and again, store them and send `{"type": "image", "url": ...}`. The
provider fetches the picture itself, so your request stays small. The tokens are the same.

**Measure on real photos.** A golden set (chapter 26) of photos with known diagnoses, checked by the agronomist, tells you
how often the first look is right, before members rely on it.
:::

:::step{type=recap}
You can now:

- put text and an image into one `HumanMessage` with content blocks;
- get a structured report from a photo;
- write system rules that limit what a wrong answer can cost;
- read an image's real token cost and decide when a photo is worth it.

Next, chapter 15: memory. Navin remembers what each member said earlier.

:::photo{src="/lesson-images/langchain/lc-14-notes.webp" alt="Handwritten notes about images: A photo is one more content block in a HumanMessage. Base64 turns its bytes into text, about a third larger. Without rules, Navin named the wrong disease and advised a spray. With rules, it sent the member to the agronomist. Our 500 by 375 photo and its question took 8,697 input tokens. Resize photos, and send them only when they help." ai="true"}
One page of notes for this chapter. (It was drawn with an earlier model, which advised a spray when it had no rules, and
counted 8,697 tokens for the same photo and question. Today's model sends the member elsewhere for a treatment, still
names the wrong disease, and counts 425.)
:::
:::
