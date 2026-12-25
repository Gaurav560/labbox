:::step{type=story title="A photo is worth a long description"}
"A black umbrella" describes a hundred umbrellas. A photo of the actual one, with its bent spoke and wooden handle,
lets its owner say "yes, that one" in a second. So the desk wants to attach a photo to each found item.

And there is a second problem: anyone can log a found item today. A prankster could fill the shelf with imaginary
phones. Until real sign-in arrives in chapter 16, only a desk that knows the **desk key** may log items, and the key
travels in a header.

Headers and bodies are older than the web. A letter has an envelope that the post office reads (the address, the
stamp, the postmark) and a letter inside that only the receiver reads. HTTP works the same way: headers outside,
body inside.

:::photo{src="/lesson-images/fastapi/stamped-envelope.webp" alt="An old cream-coloured envelope addressed in ink handwriting to Lieut. Edwin T. Carrington, with a pink stamp and a round postmark dated Nov 21 in the top right corner" credit="Gladstone Collection, Library of Congress" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Stamped_envelope_addressed_to_Lieut_Edwin_T._Carrington_LCCN2010652109.jpg"}
A stamped envelope from the American Civil War era: the address and postmark outside, the letter inside.
:::

:::mission
Make `POST /items` demand the right `X-Desk-Key` header, and add `POST /items/{item_id}/photo`, which accepts a
JPEG or PNG of up to 2 MB and saves it.
:::
:::

:::step{type=concept title="Form fields instead of JSON" file="10-files/main.py" line="27-35"}
Look at `log_found_item`'s parameters in this chapter: `Annotated[str, Form(min_length=3)]`. The desk's old kiosk
sends a plain web form, not JSON. A web **form** sends its fields as `title=red+scarf&station=University`, with the
header `content-type: application/x-www-form-urlencoded`, the format browsers have used since the early web.
`Form()` tells FastAPI to read a field from there. `curl -d "a=1&b=2"` sends exactly this.

Form reading needs the package `python-multipart`, which the lab image has; chapter 16's login form uses it again.
:::

:::step{type=try title="Anyone can log an item" file="10-files/main.py" line="27-35"}
Stop the server of the last chapter (**Ctrl + C** in its terminal), and start this chapter's Lostdesk there:

```bash run
cd /workspace/10-files && fastapi dev main.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000
```

In the second terminal, log an item with the form, and then try the same two fields as JSON:

```bash run
curl -s -w "  %{http_code}\n" -d "title=red scarf&station=University" localhost:8000/items
curl -s -w "  %{http_code}\n" --json '{"title": "red scarf", "station": "University"}' localhost:8000/items
```

```text
{"id":3,"title":"red scarf","station":"University","photo":null}  201
{"detail":[{"type":"missing","loc":["body","title"],"msg":"Field required","input":null},{"type":"missing","loc":["body","station"],"msg":"Field required","input":null}]}  422
```

The form works, and nobody asked who we are. The JSON does not work: FastAPI looked in a form for the two fields, and
found no form.
:::

:::step{type=concept title="Reading a header"}
A header is a parameter like any other, with `Header()` to say where it comes from. A browser, for example, sends the
languages its user reads in a header called `Accept-Language`. A station screen could greet people with it:

```python
from fastapi import Header

@app.get("/greeting")
def greeting(accept_language: Annotated[str | None, Header()] = None):
    ...
```

Python names cannot contain `-`, and HTTP headers usually do. So FastAPI translates: the parameter `accept_language`
reads the header `Accept-Language`. Underscores become hyphens, and capitals do not matter in header names.

The default decides what happens when the header is missing. Without a default, FastAPI answers 422 by itself. With
`= None`, your function runs, and your code decides. A door that wants a key should say **401 Unauthorized**, the status
for "you have not shown who you are" (chapter 17 makes this proper).
:::

:::step{type=task task=desk_header title="Your turn: the desk key" file="10-files/main.py" line="27-35"}
Let `log_found_item` read the header `X-Desk-Key`. When it is missing, or is not `DESK_KEY`, answer **401** with a
`detail`. With the right key, log the item as before (201). When it works, this is what three desks get, one without a
key, one that guesses, and one that knows it:

```bash run
curl -s -w "  %{http_code}\n" -d "title=red scarf&station=University" localhost:8000/items
curl -s -w "  %{http_code}\n" -d "title=red scarf&station=University" -H "X-Desk-Key: guess" localhost:8000/items
curl -s -w "  %{http_code}\n" -d "title=red scarf&station=University" -H "X-Desk-Key: riverside-desk-7" localhost:8000/items
```

```text
{"detail":"Only staff at a desk can log items"}  401
{"detail":"Only staff at a desk can log items"}  401
{"id":3,"title":"red scarf","station":"University","photo":null}  201
```

(The words of the `detail` are yours to choose.) Then press **Check**.

The usual slip, tried: naming the parameter `desk_key`. That reads a header called `Desk-Key`, so the `X-Desk-Key` the
desk sends is never seen, and every request gets your 401, even with the right key. The parameter's name decides the
header's name.
:::

:::step{type=concept title="Uploading a file"}
A URL-encoded form is made for short texts. Many bytes of a photo would need three characters there, like `%89`. So
browsers and `curl -F` send files as `multipart/form-data`: the body is split into parts, one per field, each with its own
little headers (its name, its file name, its type) and then its bytes, as they are.

FastAPI hands you an uploaded file as an **`UploadFile`**:

| Attribute or method | Gives |
|---|---|
| `photo.filename` | the name on the client's computer, like `umbrella.png` |
| `photo.content_type` | the type the client **claims**, like `image/png` |
| `await photo.read()` | the bytes, **once** |

The parameter's name is the form field's name: a parameter called `photo` reads the part called `photo`. `read()` must
be awaited, so the route is written `async def`. (Chapter 18 explains `async` and `await` in full. For now: write
`async def` for the function, and `await` before `read()`.)

Why once? A file remembers how far it has been read. After the first `read()` it stands at its end, so a second `read()`
gives nothing, and no error tells you. We sent a photo of 77 bytes to a route that reads twice: first 77 bytes, then 0.
Read once, and keep the bytes in a variable. (If you ever have to go back, `await photo.seek(0)` returns to the start.)
:::

:::step{type=example title="Worked example: the night shift's list"}
This is not in your project. After the last train, the night shift writes down what it found and uploads the list as a
text file:

```python
LISTS = Path("lists")


@app.post("/shifts/{shift_id}/list")
async def upload_list(shift_id: int, sheet: UploadFile):
    data = await sheet.read()
    LISTS.mkdir(exist_ok=True)
    path = LISTS / f"{shift_id}.txt"
    path.write_bytes(data)
    return {"filename": sheet.filename, "type": sheet.content_type, "size": len(data), "saved_as": str(path)}
```

1. `data` holds the bytes of the file, so `len(data)` is its size.
2. `Path` comes from Python's `pathlib`. `mkdir(exist_ok=True)` makes the folder if it is not there yet, `/` joins a
   folder and a name, and `write_bytes` writes the file.
3. The name on disk comes from the shift's number, not from the client.

We sent a list of three lines with `curl -F "sheet=@/tmp/night.txt" localhost:8000/shifts/7/list`:

```text
{"filename":"night.txt","type":"text/plain","size":29,"saved_as":"lists/7.txt"}
```

`-F` sends a multipart form, and `@/tmp/night.txt` means "the contents of this file". curl took `text/plain` from the
ending `.txt`. This route takes any file of any size. Yours will be more careful.
:::

:::step{type=predict title="Guess first"}
:::question
A phone sends a file with the name `../main.py`. What can happen in a route that saves under `photo.filename`?
:::
- [x] It writes over your `main.py`
- [ ] It saves `main.py` inside `photos/`
- [ ] It answers 415, because of the ending `.py`
:::explain
`photos/../main.py` is the file `main.py` in the folder above `photos/`. Nothing checks the name for you, and the type is
a separate claim: the same phone can say `image/png`. Anything from the client is input to check, and that includes a
file's name.
:::
:::

:::step{type=concept title="Never trust what the client says about a file"}
Three rules for every upload, and the reasons behind them:

1. **Check the type.** `content_type` is only what the client claims, but refusing everything that is not even
   claimed to be an image stops most mistakes. The status for "I do not accept this kind of content" is **415
   Unsupported Media Type**. (The deep dive shows how to check the bytes themselves.)
2. **Check the size.** Without a limit, one 4 GB upload fills the server's disk or memory. Lostdesk allows 2 MB,
   `MAX_PHOTO_BYTES`. The status for "too big" is **413 Content Too Large**.
3. **Choose the file name yourself.** You just saw why. We tried it with a route that saves under `photo.filename`: a
   file sent with the name `../victim.py` landed outside `photos/`, right next to `main.py`. Lostdesk saves as
   `photos/<item_id>.png`, a name it controls.
:::

:::step{type=task task=upload_photo title="Your turn: a checked upload" file="10-files/main.py" line="38-40"}
Add `POST /items/{item_id}/photo`, which takes an uploaded file in the field `photo`:

- an unknown item gives **404**;
- anything but `image/jpeg` or `image/png` gives **415** (`PHOTO_TYPES` maps them to `jpg` and `png`);
- more than 2 MB, `MAX_PHOTO_BYTES`, gives **413**;
- otherwise save the bytes as `photos/<item_id>.<ext>`, with the ending from `PHOTO_TYPES`, set the item's `"photo"` to
  that path, and give back the item's id, the uploaded name, the path and the size.

This chapter's folder has a tiny photo to send, `umbrella.png`: a 16 by 16 grey square, 77 bytes. When your route works,
send it, and look at the item afterwards:

```bash run
cd /workspace/10-files
curl -s -w "  %{http_code}\n" -F "photo=@umbrella.png" localhost:8000/items/1/photo
curl -s localhost:8000/items/1; echo
```

```text
{"item_id":1,"filename":"umbrella.png","saved_as":"photos/1.png","size":77}  200
{"id":1,"title":"black umbrella","station":"Riverside","photo":"photos/1.png"}
```

Then a text file, and a "photo" of 3 million bytes, which is really a file full of zeros:

```bash run
echo "just a note" > /tmp/notes.txt; head -c 3000000 /dev/zero > /tmp/huge.png
curl -s -w "  %{http_code}\n" -F "photo=@/tmp/notes.txt" localhost:8000/items/1/photo
curl -s -w "  %{http_code}\n" -F "photo=@/tmp/huge.png" localhost:8000/items/1/photo
```

```text
{"detail":"Send a JPEG or PNG photo"}  415
{"detail":"The photo is larger than 2 MB"}  413
```

Then press **Check**.

Three usual slips, all tried:

- `def` instead of `async def`. With `await` in it, Python refuses to even load the file: `'await' outside async function`.
- `read()` twice, first to measure the photo and then to save it. The answer is 200 with `"size":0`, and the saved photo is
  empty.
- Saving before the checks. A refused upload must not replace the photo that is there.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which header does the parameter `x_request_id: Annotated[str | None, Header()] = None` read?
:::
- [ ] `x_request_id`, exactly as it is written
- [ ] `Request-Id`, without the `X`
- [x] `X-Request-Id`, in any capitals
:::explain
Underscores become hyphens, and header names ignore capitals.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
A route has `x_desk_key: Annotated[str, Header()]`, with no default. A request comes without that header. What happens?
:::
- [x] FastAPI answers 422; your code never runs
- [ ] Your code runs, and `x_desk_key` is `None`
- [ ] FastAPI answers 401, because a key is missing
:::explain
A parameter without a default is required, wherever it comes from. That is why your route gives the header the default
`None`: then your code runs and can answer 401 itself.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
An upload is 5 MB, over the 2 MB limit. Which status fits?
:::
- [ ] 415 Unsupported Media Type
- [x] 413 Content Too Large
- [ ] 422 Unprocessable Content
:::explain
413 speaks about the size. 415 is for the wrong kind of content, and 422 for values that break a rule of your route.
:::
:::

:::step{type=deep-dive title="Go deeper: checking the bytes, cookies, and where photos really live"}
**Magic bytes.** Every PNG file starts with the same eight bytes, `89 50 4E 47 0D 0A 1A 0A` (the second to the fourth
spell `PNG`); a JPEG starts with `FF D8 FF`. Checking `data[:8]` catches a text file renamed to `.png` and sent as
`image/png`. Libraries like Pillow go further and actually open the image.

**Big uploads.** When your function starts, the whole file has already arrived: small ones wait in memory, bigger ones in
a temporary file on disk. So your 413 protects your `photos/` folder, but not the road to it. Since version 0.164
(November 2026) FastAPI can stop a body on its way, with a limit in bytes for one route, a router or the whole app:

```python
@app.post("/items/{item_id}/photo", max_body_size=3 * 1024 * 1024)
```

It counts the bytes as they come in, stops reading when there are too many, and answers `Content Too Large` with 413. We
allow 3 MB here for a photo of 2 MB, because the wrapping of a multipart body counts too. Without this setting there is
no limit at all. Many teams also let the proxy in front of the server refuse oversized bodies.

**Several files, or perhaps none.** `photos: list[UploadFile]` takes every file that was sent under the name `photos`. And
`photo: UploadFile | None = None` makes a file optional: without one, `photo` is `None`.

**Cookies.** A cookie is a small text that a server gives to a browser. From then on the browser sends it along with every
request to that server, by itself, in the header `Cookie`. FastAPI reads one with `Cookie()`, as it reads a header:

```python
@app.post("/language/{code}")
def choose_language(code: str, response: Response):
    response.set_cookie("language", code, httponly=True, secure=True)
    return {"language": code}


@app.get("/greeting")
def greeting(language: Annotated[str, Cookie()] = "en"):
    return {"language": language}
```

`httponly` hides the cookie from the JavaScript on the page, and `secure` sends it over HTTPS only. Both matter when a web
page keeps its login in a cookie. The desks of Lostdesk are programs, and programs send headers.

**Where photos live.** A folder on the server is fine for learning. Real services put files in object storage (such
as Amazon S3) and keep only the address in the database, so any number of servers can share them.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Read a header with `Header()`, knowing that `x_desk_key` means `X-Desk-Key`.
- Read web-form fields with `Form()`, and tell a form body from a JSON body.
- Accept an uploaded file with `UploadFile` in an `async def` route, read it once, and send one with `curl -F`.
- Check an upload's type and size (415, 413), and save it under a name you choose.

:::photo{src="/lesson-images/fastapi/fa-10-sketch.webp" alt="Sketchnote: Headers, forms and files. Headers travel outside the body, like an envelope. Forms send fields; files travel as multipart parts. Flow: a header says who sends it, form fields carry text, the file part carries bytes, check type and size, save under your own name. Remember: x_desk_key reads the X-Desk-Key header; UploadFile needs async def and await read(); 415: wrong type. 413: too large; Never trust the client's file name." ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 2. Lostdesk's data has shape, rules and privacy, and it speaks in precise status codes. Next,
Part 3: structure and data, starting with dependencies.
:::
