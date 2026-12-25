:::step{type=story title="A page for the office, a file for the treasurer"}
Two people at the cooperative's office do not use the phone app. The secretary wants a page on the office computer
that simply lists the hives, so she can answer callers. The treasurer wants the season's harvests in a spreadsheet,
to work out what each keeper is paid for their honey.

Neither needs a new kind of program. Hivelog can send a ready-made web page and its style sheet as **files**, exactly
as they sit in a folder, and it can send the harvests as a **CSV** file that any spreadsheet opens. Here is where the
honey in those harvests comes from: a hand-turned centrifugal extractor spins the frames and flings the honey out
without breaking the comb, so the bees can refill it.

:::photo{src="/lesson-images/express/honey-extractor.webp" alt="A steel drum with a hand crank and gears on top, holding frames inside, standing on a table beside beekeeping tools" credit="Manoj K" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3ACentrifugal_Extractor_from_Ooty_Honey_%26_Bee_Museum.JPG"}
A centrifugal honey extractor at the Honey and Bee Museum in Ooty, Tamil Nadu.
:::

:::mission
Serve the dashboard page from the `public/` folder, and send every harvest as a CSV download.
:::
:::

:::step{type=concept title="Static files with express.static" file="14-static-files/public/index.html" line="1-33"}
A **static file** is sent exactly as it is on disk: an HTML page, a style sheet, a picture, a script. Nothing is
computed per request. Open `public/index.html`: a small page with a table, and a few lines of JavaScript that **run in
the browser**, ask Hivelog's own API (`fetch("hives")`) and fill the table. The page is a client of the API, like the
phone app.

One line in it deserves a second look: `row.insertCell().textContent = value`. A hive's name was typed by a person, and
`textContent` shows it letter by letter, whatever it holds. Its neighbour `innerHTML` would read the name as HTML, and a
name with a script in it could then run code in the browser of everyone who opens the page.

Start this chapter's Hivelog in the first terminal (stop chapter 13's with **Ctrl + C** first):

```bash run
cd /workspace/14-static-files && npm run dev
```

In the second terminal, ask for the front page:

```bash run
curl localhost:3000/
```

```text
Hivelog is running. Try /health, /apiaries and /hives
```

and for the style sheet:

```bash run
curl localhost:3000/style.css
```

```text
{"error":"no route for GET /style.css"}
```

Both files are on the disk, in `public/`, but nothing sends them yet. Express's built-in middleware
`express.static(folder)` serves the files of a folder. Suppose the office kept pictures of the apiaries in a folder
`photos`, next to `app.js`:

```js
const path = require("node:path");

app.use("/photos", express.static(path.join(__dirname, "photos")));
```

For each GET request that starts with `/photos`, it takes the rest of the path and looks for a file with that name in the
folder: `GET /photos/manghar.webp` finds `photos/manghar.webp`. When there is a file, it answers with it; when there is
none, it calls `next()` and the routes get their turn. The first argument is optional. Without it, the folder's files
stand at the top of the site: `GET /manghar.webp`. And one file name is special: when the path ends at a folder, as in
`GET /`, it sends the `index.html` of that folder.

`__dirname` is the folder of the file it is written in (here, `14-static-files`), and `path.join` joins folder names
with the right separator. Why not just `"photos"`? A relative path is read from the folder **node was started in**, not
from the folder of `app.js`. Started as `node server.js` inside the chapter's folder, it works; started from anywhere
else, as servers and the checks do, every file is suddenly missing.

Everybody can read what stands in this folder, so it holds nothing but files that are meant for everybody. With
`express.static(__dirname)`, the whole project, `GET /db.js` would send your source code to anyone who asks.

`express.static` also sets the headers that let browsers cache well. This is what Hivelog sends with the front page once
the task below is done:

```text
HTTP/1.1 200 OK
X-Powered-By: Express
Accept-Ranges: bytes
Cache-Control: public, max-age=0
Last-Modified: Wed, 23 Dec 2026 21:26:07 GMT
ETag: W/"516-1a2a4cc12e2"
Content-Type: text/html; charset=utf-8
Content-Length: 1302
...
```

The `Content-Type` comes from the file's extension (`.html`, `.css`). `ETag` and `Last-Modified` let a browser ask
"has it changed since?" next time and get a short `304 Not Modified` if not (chapter 19). `max-age=0` means "check
every time"; chapter 19 shows when longer is right.

**Check yourself:** a request for `GET /logo.png` reaches `express.static`, and there is no `public/logo.png`. What
happens? (It calls `next()`; no route matches either, so chapter 9's JSON 404 answers.)
:::

:::step{type=task task=serve_static title="Your turn: serve the dashboard" file="14-static-files/app.js" line="18-24"}
Serve the files in `public/`, so that `GET /` gives the dashboard and `GET /style.css` its style sheet.

- The files stand at the top of the site: `/style.css`, not `/public/style.css`.
- It must work from whatever folder node was started in.
- Put it right after the logger, so that the log shows every file that is sent.
- The old `GET /` route, which sends the text "Hivelog is running", has done its work. Delete it: `index.html` takes its
  place.

Save, and ask again:

```bash run
curl -i localhost:3000/style.css
```

```text
HTTP/1.1 200 OK
...
Content-Type: text/css; charset=utf-8
Content-Length: 295
...

body { font-family: system-ui, sans-serif; margin: 2rem; color: #222; background: #fffdf6; }
...
```

Now open the **Preview** tab: the table fills with the hives from Postgres. The page asks for `hives` without a leading
`/`, a **relative** address, so it works both at `localhost:3000/` and inside the Preview tab, which shows Hivelog
under a longer address.

The usual slips:

- **Keeping the old `GET /` route above `express.static`.** The route answers first, and the page never shows. Check
  says `The old GET / route still answers first`.
- **`express.static("public")`**, a relative folder. It works when you run node in the chapter's folder and fails
  everywhere else; Check starts from another folder and says `the folder name is relative`.

Press **Check**.
:::

:::step{type=concept title="A download: CSV and the right headers"}
**CSV** (comma-separated values) is one of the oldest formats for tables that is still used every day: one line per row,
values separated by commas, the first line naming the columns. Every spreadsheet opens it. Its rules were finally written
down in **RFC 4180** (2005):

- lines end with `\r\n` (carriage return and line feed, the convention spreadsheets expect);
- a value that contains a comma, a double quote or a line break is put inside double quotes;
- a double quote inside such a value is doubled: `"a ""quoted"" word"`.

Without the quoting, one comma inside a name moves every value after it one column to the right, and the treasurer
pays the wrong keeper.

Two small pieces of JavaScript do the work. Here they are with notes about villages:

```js
/[",\n\r]/.test("road open");                      // false: safe as it is
/[",\n\r]/.test("road closed, take the boat");     // true: it holds a comma, so it needs quotes
'they say "the lake"'.replaceAll('"', '""');       // they say ""the lake""
```

`/[",\n\r]/` is a regular expression, a pattern for text. The brackets mean "any one of these characters": a double
quote, a comma, or one of the two characters that end a line. `replaceAll` puts two quotes where there was one.

The names have to come from other tables, because a row in `harvests` holds only `hive_id`. A `JOIN` brings them in. This
one lists the inspections of hive 3 with the hive's name:

```bash run
psql -c "SELECT i.inspected_on::text AS date, hv.name AS hive, i.brood_frames FROM inspections i JOIN hives hv ON hv.id = i.hive_id WHERE i.hive_id = 3 ORDER BY i.inspected_on, i.id"
```

```text
    date    | hive  | brood_frames
------------+-------+--------------
 2026-11-02 | MR-03 |            1
 2026-11-05 | MR-03 |            2
 2026-11-16 | MR-03 |            5
 2026-11-23 | MR-03 |            1
(4 rows)
```

A second `JOIN` after the first brings in one more table in the same way. And remember the two casts of chapter 11 for
values that go to JavaScript: `::text` for a date, `::float` for a `numeric` such as `kg`.

Two headers make the browser save the answer as a file instead of showing it:

| Header | Set with | Says |
|---|---|---|
| `Content-Type: text/csv; charset=utf-8` | `res.type("text/csv")` | what the file is |
| `Content-Disposition: attachment; filename=harvests.csv` | `res.attachment("harvests.csv")` | save it, under this name |

(`res.attachment` also sets the type from the ending of the name, so for `.csv` it does both. Writing `res.type` as well
says it plainly to the next reader.)
:::

:::step{type=predict title="Guess first"}
:::question
A hive is renamed `MR-01, east`, and the CSV writes its row as `2,MR-01, east,Manghar Ridge,2026-11-20,4.25`. How
does a spreadsheet read that row?
:::
- [ ] As five values, because the comma belongs to the name
- [x] As six values, because every comma outside quotes ends a value
- [ ] It refuses the file, because one row is longer than the header
:::explain
The comma inside the name is read as a separator: `MR-01` and ` east` become two columns, and every value after them
shifts one place to the right. In double quotes, `"MR-01, east"` is one value.
:::
:::

:::step{type=task task=csv_export title="Your turn: the harvests as CSV" file="14-static-files/routes/harvests.js" line="48-51"}
Add a route `GET /export.csv` to the harvests router, so that `GET /harvests/export.csv` sends every harvest as a CSV
file:

```text
id,hive,apiary,date,kg
2,"MR-01, east",Manghar Ridge,2026-11-20,4.25
1,BO-01,Bhilar Orchard,2026-11-28,6.5
```

- **Columns.** The first line names them: `id,hive,apiary,date,kg`. `hive` and `apiary` are names, not ids, so the query
  needs both tables.
- **Order.** The oldest harvest first. Harvests of the same day follow their ids.
- **Quoting.** By the rules above: a value that holds a comma, a double quote or a line break stands in double quotes,
  and every double quote inside it is doubled. A small function above the route, used for every value, keeps the route
  short.
- **Lines** end with `\r\n`.
- **Headers.** The type is `text/csv`, and the browser saves the answer as `harvests.csv`.

There are no harvests yet, and no hive with a comma in its name. Make both, in the second terminal:

```bash run
psql -c "UPDATE hives SET name = 'MR-01, east' WHERE id = 1"
```

```text
UPDATE 1
```

```bash run
curl -X POST localhost:3000/harvests -H "Content-Type: application/json" -d '{"hiveId":4,"date":"2026-11-28","kg":6.5}'
```

```bash run
curl -X POST localhost:3000/harvests -H "Content-Type: application/json" -d '{"hiveId":1,"date":"2026-11-20","kg":4.25}'
```

Write the route, save, and ask for the file:

```bash run
curl -i localhost:3000/harvests/export.csv
```

```text
HTTP/1.1 200 OK
X-Powered-By: Express
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename=harvests.csv
Content-Length: 110
...

id,hive,apiary,date,kg
2,"MR-01, east",Manghar Ridge,2026-11-20,4.25
1,BO-01,Bhilar Orchard,2026-11-28,6.5
```

The link at the bottom of the dashboard downloads the same file. (To put every record back as it was, run
`bash /lab/setup/hivelog.sh`. Your code stays as it is.)

`/export.csv` is a fixed path, so it is safe next to the router's other routes; if the router had a `/:id` route, the
fixed path would have to come first (chapter 4's quick check).

The usual slip: **no quoting.** The row with the comma splits, and Check says `A name with a comma must be in double
quotes`.

Press **Check**.
:::

:::step{type=try title="A photo from the field: file uploads" file="14-static-files/photos.js" line="17-31"}
Files also travel in the other direction. Meera finds a strange comb, takes a photo, and wants it in Hivelog. A photo is
not JSON: it is a long row of bytes, and the server has to take it in, look at it and keep it. `photos.js` is a small
server that does this. It is for practice, and not a part of Hivelog. Stop Hivelog with **Ctrl + C**, and start this one
in its place:

```bash run
cd /workspace/14-static-files && node photos.js
```

```text
Practice server listening on http://localhost:3100
```

In the second terminal, make a picture to send. This one is a PNG of a single yellow dot, 69 bytes, written here as text
(base64). `od` shows the first eight bytes of the file, in hex:

```bash run
echo "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR42mP4ukEeAARiAcU4RiflAAAAAElFTkSuQmCC" | base64 -d > /tmp/comb.png
od -An -tx1 -N8 /tmp/comb.png
```

```text
 89 50 4e 47 0d 0a 1a 0a
```

Every PNG file begins with these eight bytes, and every JPEG file with `ff d8 ff`. The server will use that. Now send
the file. `--data-binary @/tmp/comb.png` makes it the body of the request, byte for byte:

```bash run
curl -i -X POST localhost:3100/photos -H "Content-Type: image/png" --data-binary @/tmp/comb.png
```

```text
HTTP/1.1 201 Created
X-Powered-By: Express
Location: /photos/72451c6e-d13a-43b6-8fd9-af6472400d78.png
...

{"photo":"/photos/72451c6e-d13a-43b6-8fd9-af6472400d78.png","bytes":69}
```

(Your picture has another name.) Read the route in the editor, from top to bottom:

- **`express.raw`** (line 18) is a sister of `express.json`. It reads the body and changes nothing in it: `req.body` is
  then a **Buffer**, Node's type for a row of bytes. It takes only the kinds in the list `type`. For any other
  `Content-Type`, `req.body` stays `undefined`, and line 21 answers 415.
- **The first bytes** (lines 23 to 25) tell what the file is. The header `Content-Type` tells only what the sender wrote.
- **Our own name** (line 27). `randomUUID()` makes a long random name, and the ending comes from our own list. A name
  that the sender chose could be `../app.js`, and `writeFile` would replace our code with it. Or `comb.html`, and our
  server would show everybody a web page that a stranger wrote.
- **A folder of its own** (lines 28 and 29): `uploads/`, and not `public/`, which holds what we wrote ourselves.

Line 33 sends the pictures out again, with the same `express.static` as the dashboard:

```bash run
cd /workspace/14-static-files && ls uploads
curl -I localhost:3100/photos/$(ls uploads | head -1)
```

```text
72451c6e-d13a-43b6-8fd9-af6472400d78.png
HTTP/1.1 200 OK
...
Content-Type: image/png
Content-Length: 69
...
```

Now play the stranger. First send a web page that calls itself a picture, then six million empty bytes:

```bash run
curl -X POST localhost:3100/photos -H "Content-Type: image/png" -d "<h1>Sign in again</h1>"
```

```text
{"error":"Content-Type says picture, and the file is none"}
```

```bash run
head -c 6000000 /dev/zero | curl -X POST localhost:3100/photos -H "Content-Type: image/png" --data-binary @-
```

```text
{"error":"a picture may have 5 MB at most"}
```

The second answer comes from `limit: "5mb"` in line 18. `express.raw` holds the whole picture in memory, so a hundred
uploads at the same moment can already take 500 MB. (Without this option, Express stops at 100 KB, too little for a
photo.) One question is still open here: who is sending? In Hivelog, this route belongs behind the sign-in of chapter 15.

**Forms send files in another shape.** The JavaScript of a page can send a file just as curl did:
`fetch("photos", { method: "POST", body: file })`. An HTML form needs the attribute `enctype="multipart/form-data"`
(without it, a form sends only the **name** of the file). It then packs all its fields and files into one body. curl does
the same with `-F`. The route `/echo` sends such a body back to us, so let us read one, with a small text file in the
place of the photo:

```bash run
echo "queen seen, 6 frames" > /tmp/note.txt
curl localhost:3100/echo -F "comment=two queen cells" -F "photo=@/tmp/note.txt"
```

```text
--------------------------UFvZObQHo8aemPKj8GDTGc
Content-Disposition: form-data; name="comment"

two queen cells
--------------------------UFvZObQHo8aemPKj8GDTGc
Content-Disposition: form-data; name="photo"; filename="note.txt"
Content-Type: text/plain

queen seen, 6 frames

--------------------------UFvZObQHo8aemPKj8GDTGc--
```

Two **parts**, each with small headers of its own, and between them a line that the sender made up, the **boundary**.
Express has nothing that takes this apart. Node has something, the method `formData()` of `fetch`'s `Request`, but its
documentation marks it as deprecated: it keeps the whole body in memory, and it is meant only for answers from servers
that you trust. What strangers send needs a parser that reads piece by piece and stops at a limit, and that is a
package. So we took the plain body above: one picture for each request, and nothing to install.

**On your own computer: multer**, the Express team's package for such forms. (The machine of this lab has no internet,
so `npm install` cannot fetch it here.)

```bash
npm install multer
```

```js
const multer = require("multer");
const upload = multer({ dest: "uploads/", limits: { fileSize: 5 * 1024 * 1024, files: 1 } });

app.post("/photos", upload.single("photo"), (req, res) => {
  res.status(201).json({ file: req.file.filename, bytes: req.file.size, comment: req.body.comment });
});
```

`"photo"` is the name of the file field in the form. We ran it with multer 2.5.0 and sent
`-F "comment=two queen cells" -F "photo=@comb.png"`:

```text
{"file":"a93a0d003be83ef8ddecd9174018397c","bytes":69,"comment":"two queen cells"}
```

multer makes the random name for you. Three things stay your work. Set `limits`: without them, a file may have any size.
Look at the first bytes: `req.file.mimetype` is again only what the sender wrote. And answer its errors: for a file that
is too big, the error handler gets an error with the `code` `LIMIT_FILE_SIZE` and no `status`, so chapter 9's handler
would answer 500 instead of 413.

**Where do the pictures live?** As long as Hivelog runs once, a folder on its disk is fine. A second copy of Hivelog
(chapter 20) has another disk, and it answers 404 for a photo that the first copy saved. Then the files move to an
**object storage**, a service that keeps files for all copies; Amazon S3 is the best known. In both cases Postgres keeps
only what somebody will ask for: which hive, which file, how big, and when.

Stop the practice server with **Ctrl + C**, and start Hivelog again with `npm run dev`.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the dashboard's JavaScript ask for `hives` rather than `/hives`?
:::
- [ ] Because `fetch` adds the slash itself, so `/hives` would ask for `//hives`
- [ ] Because `/hives` belongs to the API, and a page may only ask for files
- [x] So that it also works where the app sits below a longer address
:::explain
The browser completes a relative address from the page's own address, so `hives` travels with the page. `/hives` always
means the top of the host, which inside the Preview tab is not Hivelog.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `res.attachment("harvests.csv")` change?
:::
- [x] The browser saves the answer under that name instead of showing it
- [ ] Express sends the file `harvests.csv` from the server's disk
- [ ] The answer is compressed, so that the download is smaller
:::explain
It adds the header `Content-Disposition: attachment; filename=harvests.csv`. Without it, a browser may show the CSV as
text. The header asks it to download, under a sensible name.
:::
:::

:::step{type=deep-dive title="Go deeper: big files, front ends and caching"}
**Names are text, not HTML.** See what `textContent` does for the page. With Hivelog running, add a hive with an HTML
tag in its name:

```bash run
curl -X POST localhost:3000/hives -H "Content-Type: application/json" -d '{"name":"<b>MR-04</b>","apiaryId":1}'
```

Reload the Preview tab: the last row says `<b>MR-04</b>`, letter by letter. With `innerHTML` it said MR-04 in bold
when we tried it: the browser had obeyed the tag. Making a page obey somebody else's tags is an attack with a name,
**cross-site scripting** (XSS), and chapter 16 adds a second lock against it.

**Streaming.** `express.static` never loads a whole file into memory. It reads a piece, sends it, and reads the next one.
We put a film of 300 MB into `uploads/` and fetched it from the practice server `photos.js`: its memory went from 70 MB
up to 139 MB. A route that reads the whole file first (`fs.readFile`, then `res.send`) went up to 365 MB for one visitor,
and to 948 MB for three at the same time. Sending something piece by piece is called **streaming**, and a long answer of
your own can do it too: write every line to `res` as it comes from Postgres (`res.write(line)`, and `res.end()` after the
last one), with a cursor or the `pg-query-stream` package. A hundred thousand harvests then need hardly more memory than
ten.

**Front ends.** Real dashboards are usually built with a front-end framework (React, Vue, Svelte) into a folder of
static files, which Express (or a CDN) serves exactly like `public/` here. The API and the page stay separate programs.

**Cache for ever, safely.** Build tools put a fingerprint in file names (`app.3f9a2c.js`), so the file can be cached
for a year (`express.static(dir, { maxAge: "1y", immutable: true })`): a new version gets a new name. The HTML page,
which points at them, keeps `max-age=0`.

**Spreadsheet injection.** A cell that starts with `=` is run as a formula by spreadsheets. Exports of text that users
typed often prefix such values with a `'` so they stay text.
:::

:::step{type=recap}
You can now:

- serve a folder of static files with `express.static`, and know why the folder must be an absolute path;
- explain the caching headers `express.static` sets (`ETag`, `Last-Modified`, `Cache-Control`);
- write correct CSV: a header line, `\r\n` endings, and quoting by RFC 4180;
- send a download with `res.type` and `res.attachment`;
- take in a file: the raw body, a size limit, a look at the first bytes, a name of your own, and what a form sends
  instead.

That completes Part 3. Next, Part 4 starts with chapter 15: who is calling, with passwords and signed tokens.
:::
