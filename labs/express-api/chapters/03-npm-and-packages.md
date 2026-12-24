:::step{type=story title="Where did Express come from?"}
In chapter 1 the first line of `app.js` was `require("express")`, and it simply worked. But Express is not part of
Node. Somebody wrote it, published it, and this lab put a copy where Node could find it. On your own laptop, in a new
project, `require("express")` fails until you **install** it.

Real projects use dozens of packages written by other people: Express for routing, `pg` for Postgres, `zod` for
checking data, and each of those uses more packages of its own. Express alone brings 64 more. Somebody has to keep
track of which ones, which versions, and how to get exactly the same set on every machine, from your laptop to the
server. That somebody is **npm**, and its notebook is a file called `package.json`.

:::mission
Give Hivelog two npm scripts, `npm start` and `npm run dev`, then install Express 5 into the project yourself and read
what npm wrote down.
:::
:::

:::step{type=concept title="Packages, the registry and npm"}
A **package** is a folder of code with a description file, `package.json`, that says its name, its version and what
it needs. Packages live in the **npm registry**, a public library on the internet (registry.npmjs.org) holding more
than three million of them. **npm** (installed together with Node) is the program that downloads packages from the
registry and keeps your project's list up to date.

Packages are shipped the way goods are: standard boxes with a label outside saying what is inside, where it is going
and what it needs, so any port in the world can handle any box. A package's label is its `package.json`.

:::photo{src="/lesson-images/express/containers.webp" alt="Long stacks of red, orange, blue and green shipping containers at a port, with tall cranes behind them" credit="AgainErick" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3AShipping_container_stacks_-_Port_of_Rotterdam_-_2017_-_1.jpg"}
Shipping container stacks at the Port of Rotterdam.
:::

Three words you will meet all the time:

| Word | Means | In Hivelog |
|---|---|---|
| **dependency** | a package your project needs to run | `express` |
| **`node_modules/`** | the folder where npm puts installed packages, inside your project | 65 folders after installing Express |
| **lockfile** (`package-lock.json`) | the exact version of every package that was installed, and where it came from | `express` 5.3.0 and its 64 helpers |

When your code says `require("express")`, Node looks for a folder `node_modules/express` in the file's folder, then
in each folder above it, up to the top of the disk. That is how a package installed in a project becomes available
to every file in it.

**Check yourself:** you delete `node_modules/` by mistake. Is the project broken for good? (No: `package.json` and
the lockfile still say what was installed, and `npm install` puts it all back.)
:::

:::step{type=history title="npm, and the eleven lines that broke the web"}
:::before{title="Copy the file and hope"}
Before package managers, sharing code meant downloading a file from somebody's website and copying it into your
project. Nobody knew which version they had, updates meant downloading again by hand, and two libraries that needed
different versions of a third one could not live together.
:::

**Isaac Z. Schlueter** released npm in January 2010, less than a year after Node itself (May 2009). It has been shipped
with Node since 2011, and GitHub bought the company behind it, npm, Inc., in 2020. Two ideas made it work: every package
says which versions of others it can work with, and every project gets its own `node_modules`, so two projects on one
laptop never fight over versions.

Then, on 22 March 2016, a developer removed all his packages from the registry after a dispute. One of them was
**left-pad**, eleven lines of code that add spaces to the left of a text. Thousands of projects, including the tools
behind React and Babel, depended on it through other packages, and their installs failed around the world within
hours. npm restored the package and changed its rules: a package that others depend on can no longer simply be
removed.

:::solved
**Exact, repeatable installs.** Every project lists what it needs in `package.json`, and since npm 5 (2017)
`package-lock.json` records the exact version of everything installed, so a server installs precisely what you tested.
:::

:::timeline
- **2010** Isaac Z. Schlueter releases npm (January).
- **2011** npm ships with Node.
- **2016** left-pad is removed and installs break worldwide (22 March); npm changes its unpublish rules.
- **2017** npm 5 adds `package-lock.json`.
- **2020** GitHub acquires npm, Inc.
:::
:::

:::step{type=concept title="package.json, field by field" file="03-npm-and-packages/package.json" line="1-6"}
Open `03-npm-and-packages/package.json`. It is a JSON file with four fields so far:

```json
{
  "name": "hivelog",
  "version": "1.0.0",
  "private": true,
  "description": "The hive records API of a beekeepers' cooperative"
}
```

- `name`: the project's name, lowercase, no spaces.
- `version`: its own version (the step **Version numbers and ranges**, below, explains the three numbers).
- `private: true`: a safety catch. npm refuses to publish this project to the public registry by accident.
- `description`: one line saying what it is.

Two more fields come in this chapter:

- **`scripts`**: named commands. Every project can then be started the same way, whatever its files are called, and the
  commands are written down instead of remembered.
- **`dependencies`**: the packages it needs, each with a **version range**: `"express": "^5.3.0"`. npm adds this
  line for you when you install.

Here is the first one in a small project that has nothing to do with Hivelog. Each key in `scripts` is a name, each value
is the command it stands for:

```json
{
  "name": "notebook",
  "version": "1.0.0",
  "scripts": {
    "today": "date +%A",
    "count": "ls | wc -l"
  }
}
```

`npm run today` first shows the command it is about to run, then runs it:

```text
> notebook@1.0.0 today
> date +%A

Wednesday
```

JSON is strict: keys and texts in double quotes, commas **between** items and never after the last one.

`npm init -y` writes a starting `package.json` for a new project with default answers (`-y` means "yes to
everything"). In an empty folder it wrote this, which you can compare with Hivelog's:

```text
Wrote to /tmp/e/package.json:

{
  "name": "e",
  "version": "1.0.0",
  "description": "",
  "main": "index.js",
  "scripts": {
    "test": "echo \"Error: no test specified\" && exit 1"
  },
  "keywords": [],
  "author": "",
  "license": "ISC",
  "type": "commonjs"
}
```

The name is taken from the folder (`e`), the placeholder `test` script only prints an error, and `"type": "commonjs"`
says that the files use `require` (the deep dive below names the other way).
:::

:::step{type=task task=npm_script title="Your turn: npm start and npm run dev" file="03-npm-and-packages/package.json" line="1-6"}
Give Hivelog two scripts in `package.json`:

- `start`, which runs `node server.js`;
- `dev`, which runs `node --watch server.js` (it restarts Hivelog every time you save one of its files).

They go in a new field, `scripts`, after `description`. The notebook project in the step before shows the shape.

When you have saved the file, let npm list what it found (in the second terminal, or in the first after a Ctrl + C):

```bash run
cd /workspace/03-npm-and-packages && npm run
```

```text
Lifecycle scripts included in hivelog@1.0.0:
  start
    node server.js
available via `npm run`:
  dev
    node --watch server.js
```

`start` is one of npm's four special names (`start`, `test`, `stop`, `restart`), so it runs as plain `npm start`; any
other script runs as `npm run NAME`. (npm even has a default for `start`: a project without that script, but with a
file `server.js`, runs `node server.js`. So `npm start` worked before you wrote anything. Written down, nobody has to
know that.)

Now start Hivelog with your own script. In the first terminal, stop the server of chapter 2 with **Ctrl + C**, then:

```bash run
cd /workspace/03-npm-and-packages && npm run dev
```

```text
> hivelog@1.0.0 dev
> node --watch server.js

Hivelog listening on http://localhost:3000
```

Leave it running, change the welcome text in `app.js`, and save. Node clears the terminal, so for a moment it looks as if
something went wrong. It did not: Hivelog started again by itself, and these lines say so:

```text
Change detected in '/workspace/03-npm-and-packages/app.js'
Restarting 'server.js'
Hivelog listening on http://localhost:3000
```

Node watches the files that Hivelog has loaded: `server.js`, `app.js` and every file they `require`. A change to
`package.json` restarts nothing; for that you stop and start it yourself. (Older courses install a package named
**nodemon** for this job. Node does it alone now.)

**From here on this is how you start Hivelog in every chapter**, and you no longer have to restart it after a change.

The usual slips:

- **A trailing comma** after the last item, or single quotes: the file is no longer JSON, npm stops with a
  `JSON.parse` error, and Check says `package.json is not valid JSON`.
- **`npm test`** without a test script answers `npm error Missing script: "test"`. Nothing is wrong: Hivelog gets
  tests in chapter 17.

Press **Check**.
:::

:::step{type=concept title="Version numbers and ranges"}
Almost every package numbers its versions with three numbers, **MAJOR.MINOR.PATCH**, a rule called **semantic
versioning** (semver):

| Part | Goes up when | Express example |
|---|---|---|
| **MAJOR** | something changes so that old code may break | 4.x to 5.0.0 (2024): some old ways of writing routes were removed |
| **MINOR** | new features are added, old code keeps working | 5.1.0, 5.2.0, 5.3.0 |
| **PATCH** | only bugs are fixed | 5.3.1 would fix 5.3.0 |

A **range** in `package.json` says which versions your project accepts:

| Range | Accepts | Why |
|---|---|---|
| `^5.3.0` | 5.3.0 and any later 5.x (5.4.0, 5.9.2), never 6.0.0 | the default: new features and fixes, no breaking changes |
| `~5.3.0` | 5.3.0 and later 5.3.x patches only | more careful |
| `5.3.0` | exactly that one | the most careful, and the most work to update |
| `^0.6.2` | 0.6.2 and later 0.6.x, never 0.7.0 | below 1.0.0 a package is still unfinished, and any new minor may break things |

The range is a promise about **which** versions are fine. The lockfile records which one was **actually** installed,
so a fresh install months later gets the same 5.3.0 you tested, until you choose to update.

You ask for a package with `npm install NAME@VERSION`, and one number is enough for the version: `cors@2` means "the
newest one whose major is 2". We tried it in an empty project. npm answered `added 3 packages in 709ms` and wrote the
range into `package.json` for us:

```json
"dependencies": {
  "cors": "^2.8.6"
}
```
:::

:::step{type=predict title="Guess first"}
:::question
`package.json` says `"express": "^5.3.0"`. Express 6.0.0 comes out next year. You make a fresh copy of the project,
with its `package.json` and its `package-lock.json`, and run `npm install` there. Which version do you get?
:::
- [ ] 6.0.0, because npm always takes the newest version there is
- [ ] The newest 5.x of that day, because the range allows it
- [x] 5.3.0, because the lockfile names that exact version
:::explain
The copy has the lockfile, and npm installs exactly what it says. Without a lockfile you would get the newest 5.x, and
still never 6.0.0: `^` allows minor and patch updates only. A major version may break your code, so you move to it on
purpose, after reading its migration guide (Express publishes one for 4 to 5).
:::
:::

:::step{type=task task=read_semver title="Your turn: install Express 5 yourself" file="03-npm-and-packages/package.json" line="1-6"}
This chapter's Hivelog has no Express of its own yet. (It runs all the same, because this lab keeps a shared copy
where Node finds it. On your own machine it would not.) Install `express` into this project, asking for the newest
version whose major is 5. The `cors` example in the step **Version numbers and ranges** shows the form.

npm installs into the project of the folder you are in, so go there first, in the second terminal:

```bash run
cd /workspace/03-npm-and-packages
```

Then type the install command yourself. npm answers with one line:

```text
added 65 packages in 712ms
```

**What npm changed.** `package.json` gained a `dependencies` field with the range for Express, `^5.3.0`, and two new
things appeared: `package-lock.json` and the folder `node_modules/` (65 folders, about 4 MB). You can always get that
folder back. Throw it away, and let npm rebuild it from the lockfile:

```bash run
cd /workspace/03-npm-and-packages && rm -rf node_modules && npm install
```

```text
added 65 packages in 518ms
```

`npm ls` shows the top of the tree, and `npm ls --all` everything Express brought with it:

```bash run
npm ls
```

```text
hivelog@1.0.0 /workspace/03-npm-and-packages
└── express@5.3.0
```

And here is Express's entry in the lockfile: the exact version, the address it came from, and an `integrity` fingerprint
that npm checks, so a changed download is refused.

```bash run
grep -A 3 '"node_modules/express"' package-lock.json
```

```text
    "node_modules/express": {
      "version": "5.3.0",
      "resolved": "https://registry.npmjs.org/express/-/express-5.3.0.tgz",
      "integrity": "sha512-qCqy1xSoaugxOD4IVHb1ZWdkvCF2W3aE2okKouWj8VwJ+ztskSiXoBnCSJqfKT+cVPJhuJqe9YLbY425+Zh00g==",
```

**This lab has no internet.** It keeps a local copy of the npm files for every package this course uses, and npm is
set to use only that copy. On your own machine, the same command downloads from the registry. Ask for something the
lab does not have, such as Express 4, and npm says so at once instead of waiting:

```text
npm error code ENOTCACHED
npm error request to https://registry.npmjs.org/array-flatten failed: cache mode is 'only-if-cached' but no cached response is available.
```

(`array-flatten` is one of Express 4's helpers.) Your `package.json` stays as it was.

The usual slip: **running npm install in the wrong folder**, such as `/workspace`. There is no `package.json` there,
so npm looks in the folders above it, finds this lab's shared packages at the top of the disk, may not touch them, and
stops with `npm error code EACCES` ("permission denied"). On your own machine it would quietly start a new project in
the wrong folder. Either way Check says `express is not in dependencies yet`: go into the chapter's folder and install
again.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why do teams commit `package-lock.json` to Git, but not `node_modules/`?
:::
- [x] npm can rebuild the whole folder from the small lockfile
- [ ] Git refuses folders that hold more than a few thousand files
- [ ] The packages in it belong to other people, who do not allow copies
:::explain
You just saw it: the folder was gone, and `npm install` put the same 65 packages back. So `node_modules/` goes in
`.gitignore` (Git without fear, chapter 13), and everyone who clones the project runs `npm install` once.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which range accepts Express 5.4.0 but not 6.0.0?
:::
- [ ] `~5.3.0`
- [x] `^5.3.0`
- [ ] `5.3.0`
:::explain
`^` allows any newer minor and patch within major 5. `~` only allows 5.3.x, and a plain number allows one version.
:::
:::

:::step{type=deep-dive title="Go deeper: dev dependencies, npx, updates and supply chains"}
**devDependencies.** Packages needed only while you build or test (a test helper such as supertest, chapter 17) go in
`devDependencies` with `npm install --save-dev NAME`. A production server installs with `npm ci --omit=dev` and leaves
them out.

**npm ci.** `npm ci` installs exactly what the lockfile says and refuses if `package.json` and the lockfile disagree.
Build servers use it for repeatable installs.

**npx.** `npx` runs the command of a package without adding that package to your project. Chapter 19 puts Hivelog under
load with a tool named autocannon, and this lab holds it already, so you can call it now:

```bash run
cd /workspace/03-npm-and-packages && npx autocannon --version
```

```text
autocannon v9.0.0
node v26.15.1
```

On your own machine npx downloads a package that is not there yet, after asking you, and keeps it in npm's cache, outside
your project. That is handy for a tool you need once. Read the name twice before you press Enter: npx runs whatever the
registry has under it, so a typing mistake can run a stranger's program.

**Updates.** `npm outdated` lists packages with newer versions; `npm update` moves them within their ranges. Read a
package's changelog before a major update. `npm outdated` has to ask the registry, so try it on your own machine: here it
stops with `ENOTCACHED`.

**The supply chain.** Every dependency is code from strangers that runs with your app's permissions. Teams keep the
list short, prefer well-maintained packages, check `npm audit` for known security problems, and keep the lockfile, so
nothing changes without a commit. (`npm audit` asks the registry too. In this lab it says `found 0 vulnerabilities`
without having asked anybody, so do not believe it here.) left-pad was about availability; later incidents involved
packages taken over by attackers, which is why the lockfile's integrity fingerprints matter.

**ES modules.** Writing `"type": "module"` in `package.json` makes `.js` files use `import` and `export` instead of
`require` (JavaScript from zero, chapter 13). Express works either way, and its own guide shows both; this course uses
`require`, the guide's first form.
:::

:::step{type=recap}
You can now:

- explain packages, the npm registry, `node_modules/`, dependencies and the lockfile;
- read and edit `package.json`, and run commands with `npm start` and `npm run NAME`;
- install a package with `npm install name@version`, and see the tree with `npm ls`;
- read version numbers (MAJOR.MINOR.PATCH) and ranges (`^`, `~`, exact).

Next, chapter 4: routes with parameters, and creating a hive with POST.
:::
