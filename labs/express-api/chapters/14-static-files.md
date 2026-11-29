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

:::step{type=concept title="Static files with express.static" file="14-static-files/public/index.html" line="1-28"}
A **static file** is sent exactly as it is on disk: an HTML page, a style sheet, a picture, a script. Nothing is
computed per request. Open `public/index.html`: a small page with a table, and a few lines of JavaScript that **run in
the browser**, ask Hivelog's own API (`fetch("hives")`) and fill the table. The page is a client of the API, like the
phone app.

Express's built-in middleware `express.static(folder)` serves a folder:

```js
const path = require("node:path");
app.use(express.static(path.join(__dirname, "public")));
```

For each GET request, it looks for a file with that path inside the folder. `GET /style.css` finds
`public/style.css`; `GET /` finds `public/index.html` (a folder's default page). When there is a file, it answers with
it; when there is none, it calls `next()` and the routes get their turn.

`__dirname` is the folder of the file it is written in (here, `14-static-files`), and `path.join` joins folder names
with the right separator. Why not just `"public"`? A relative path is read from the folder **node was started in**, not
from the folder of `app.js`. Started as `node server.js` inside the chapter's folder, it works; started from anywhere
else, as servers and the checks do, every file is suddenly missing.

`express.static` also sets the headers that let browsers cache well. Captured from Hivelog:

```text
HTTP/1.1 200 OK
X-Powered-By: Express
Accept-Ranges: bytes
Cache-Control: public, max-age=0
Last-Modified: Sun, 29 Nov 2026 11:01:05 GMT
ETag: W/"3fa-1a226f73897"
Content-Type: text/html; charset=utf-8
Content-Length: 1018
```

The `Content-Type` comes from the file's extension (`.html`, `.css`). `ETag` and `Last-Modified` let a browser ask
"has it changed since?" next time and get a short `304 Not Modified` if not (chapter 19). `max-age=0` means "check
every time"; chapter 19 shows when longer is right.

**Check yourself:** a request for `GET /logo.png` reaches `express.static`, and there is no `public/logo.png`. What
happens? (It calls `next()`; no route matches either, so chapter 9's JSON 404 answers.)
:::

:::step{type=task task=serve_static title="Your turn: serve the dashboard" file="14-static-files/app.js" line="18-25"}
Serve the files in `public/`, so that `GET /` gives the dashboard and `GET /style.css` its style sheet.

Step by step:

1. At the top of `app.js`, add `const path = require("node:path");`.
2. Right after `app.use(logger);`, add `app.use(express.static(path.join(__dirname, "public")));`.
3. Delete the old `GET /` route (it sends the text "Hivelog is running") and the TODO: `index.html` takes its place.
4. Open the **Preview** tab: the table fills with the hives from Postgres. The page asks for `hives` without a leading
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
**CSV** (comma-separated values) is the oldest common format for tables: one line per row, values separated by commas,
the first line naming the columns. Every spreadsheet opens it. Its rules were finally written down in **RFC 4180**
(2005):

- lines end with `\r\n` (carriage return and line feed, the convention spreadsheets expect);
- a value that contains a comma, a double quote or a line break is put inside double quotes;
- a double quote inside such a value is doubled: `"a ""quoted"" word"`.

Without the quoting, one comma inside a name moves every value after it one column to the right, and the treasurer
pays the wrong keeper.

Two headers make the browser save the answer as a file instead of showing it:

| Header | Set with | Says |
|---|---|---|
| `Content-Type: text/csv; charset=utf-8` | `res.type("text/csv")` | what the file is |
| `Content-Disposition: attachment; filename=harvests.csv` | `res.attachment("harvests.csv")` | save it, under this name |
:::

:::step{type=predict title="Guess first"}
:::question
A hive is renamed `MR-01, east`, and the CSV writes its row as `2,MR-01, east,Manghar Ridge,2026-11-20,4.25`. How
does a spreadsheet read that row?
:::
- [ ] Correctly: five values
- [x] As six values: `MR-01` and ` east` become two columns, and every value after them shifts one place right
- [ ] It refuses the file
:::explain
The comma inside the name is read as a separator. Quoted, `"MR-01, east"` is one value. We tried both, and Check shows
the difference line by line.
:::
:::

:::step{type=task task=csv_export title="Your turn: the harvests as CSV" file="14-static-files/routes/harvests.js" line="48-51"}
Add `GET /export.csv` to the harvests router, so `GET /harvests/export.csv` sends every harvest as a CSV file:

```text
id,hive,apiary,date,kg
2,"MR-01, east",Manghar Ridge,2026-11-20,4.25
1,BO-01,Bhilar Orchard,2026-11-28,6.5
```

Oldest first (by date, then by id), with the hive's and the apiary's names joined in.

Step by step:

1. Delete the TODO and write a small helper above the route, `function csvValue(value) { ... }`: turn the value into
   text with `String(value)`; if it contains `"`, `,`, `\n` or `\r` (a regular expression such as `/[",\n\r]/` tests
   all four), return it in double quotes with every `"` doubled (`text.replaceAll('"', '""')`); otherwise return it
   as it is.
2. `router.get("/export.csv", async (req, res) => { ... })` with one query: harvests joined to hives and apiaries,
   `h.harvested_on::text AS date`, `h.kg::float AS kg`, `ORDER BY h.harvested_on, h.id`.
3. Build the lines: the header, then each row's five values passed through `csvValue` and joined with `,`.
4. `res.type("text/csv").attachment("harvests.csv").send(lines.join("\r\n") + "\r\n");`
5. Record two harvests (or use the link at the bottom of the dashboard), then:

```text
$ curl -i localhost:3000/harvests/export.csv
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

(We renamed hive 1 to `MR-01, east` with psql to test the quoting:
`psql -c "UPDATE hives SET name = 'MR-01, east' WHERE id = 1"`. Reset lab puts it back.)

`/export.csv` is a fixed path, so it is safe next to the router's other routes; if the router had a `/:id` route, the
fixed path would have to come first (chapter 4's quick check).

The usual slip: **no quoting.** The row with the comma splits, and Check says `A name with a comma must be in double
quotes`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the dashboard's JavaScript ask for `hives` rather than `/hives`?
:::
- [ ] Express needs it
- [x] A relative address is resolved from the page's own address, so it works wherever the page is served from, including the Preview tab's longer address
- [ ] It is faster
:::explain
`/hives` always means the top of the host, which inside the Preview tab is not Hivelog. Relative addresses travel with
the page.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `res.attachment("harvests.csv")` change?
:::
- [ ] The file's content
- [x] It adds `Content-Disposition: attachment; filename=harvests.csv`, so the browser saves the answer as a file
- [ ] It compresses it
:::explain
Without it, a browser may show the CSV as text. The header asks it to download, under a sensible name.
:::
:::

:::step{type=deep-dive title="Go deeper: big files, front ends and caching"}
**Streaming.** For a hundred thousand harvests, building one big text in memory is wasteful. Node can **stream**: write
each line to `res` as it is read from Postgres (`res.write(line)`, then `res.end()`), with a cursor or the
`pg-query-stream` package, so memory stays small whatever the size.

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
- send a download with `res.type` and `res.attachment`.

That completes Part 3. Next, Part 4 starts with chapter 15: who is calling, with passwords and signed tokens.
:::
