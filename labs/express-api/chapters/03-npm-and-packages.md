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

**Isaac Z. Schlueter** released npm in January 2010, a year after Node itself; it has been shipped with Node since
2011, and GitHub bought the company behind it, npm, Inc., in 2020. Two ideas made it work: every package says which
versions of others it can work with, and every project gets its own `node_modules`, so two projects on one laptop
never fight over versions.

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
- `version`: its own version (the next step explains the three numbers).
- `private: true`: a safety catch. npm refuses to publish this project to the public registry by accident.
- `description`: one line saying what it is.

Two more fields come in this chapter:

- **`scripts`**: named commands. `"start": "node server.js"` means `npm start` runs `node server.js`. Every project
  then starts the same way, whatever its files are called, and the commands are written down instead of remembered.
- **`dependencies`**: the packages it needs, each with a **version range**: `"express": "^5.3.0"`. npm adds this
  line for you when you install.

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
  "license": "ISC"
}
```

The name is taken from the folder (`e`), and the placeholder `test` script only prints an error.
:::

:::step{type=task task=npm_script title="Your turn: npm start and npm run dev" file="03-npm-and-packages/package.json" line="1-6"}
Give Hivelog two scripts in `package.json`:

- `start`, which runs `node server.js`;
- `dev`, which runs `node --watch server.js` (it restarts Hivelog every time you save a file).

Step by step:

1. After the `description` line, add a comma, then a new field: `"scripts": { "start": "node server.js", "dev": "node --watch server.js" }`.
   JSON is strict: keys and texts in double quotes, commas **between** items and never after the last one.
2. `cd /workspace/03-npm-and-packages`, then `npm run` lists your scripts:

```text
Lifecycle scripts included in hivelog@1.0.0:
  start
    node server.js
available via `npm run-script`:
  dev
    node --watch server.js
```

   `start` is one of npm's special names, so it runs as plain `npm start`; any other script runs as `npm run NAME`.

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

The range is a promise about **which** versions are fine. The lockfile records which one was **actually** installed,
so a fresh install months later gets the same 5.3.0 you tested, until you choose to update.
:::

:::step{type=predict title="Guess first"}
:::question
`package.json` says `"express": "^5.3.0"`. Express 6.0.0 comes out next year. You run `npm install` on a fresh copy
of the project. Which version do you get?
:::
- [ ] 6.0.0, the newest
- [x] 5.3.0 from the lockfile; and even without a lockfile, never 6.x, because `^` stops below the next major
- [ ] Whatever the server has
:::explain
`^` allows minor and patch updates only. A major version may break your code, so you move to it on purpose, after
reading its migration guide (Express publishes one for 4 to 5).
:::
:::

:::step{type=task task=read_semver title="Your turn: install Express 5 yourself" file="03-npm-and-packages/package.json" line="1-6"}
This chapter's Hivelog has no Express of its own yet. Install it into the project, asking for the newest 5.x.

Step by step:

1. Make sure you are in the chapter's folder: `cd /workspace/03-npm-and-packages`.
2. `npm install express@5` (`@5` means "the newest version whose major is 5"):

```text
added 65 packages in 369ms
```

3. Look at what npm changed. `package.json` gained `"dependencies": { "express": "^5.3.0" }`, and two new things
   appeared: `node_modules/` (65 folders, 3.8 MB) and `package-lock.json`.
4. `npm ls` shows the top of the tree:

```text
hivelog@1.0.0 /workspace/03-npm-and-packages
└── express@5.3.0
```

   and `npm ls --all` shows everything Express brought with it, starting with `accepts@2.0.0` and `body-parser@2.4.0`.
5. Open `package-lock.json` and find Express's entry: the exact version, the address it came from, and an
   `integrity` fingerprint that npm checks, so a changed download is refused.

```text
    "node_modules/express": {
      "version": "5.3.0",
      "resolved": "https://registry.npmjs.org/express/-/express-5.3.0.tgz",
      "integrity": "sha512-qCqy1xSoaugxOD4IVHb1ZWdkvCF2W3aE2okKouWj8VwJ+ztskSiXoBnCSJqfKT+cVPJhuJqe9YLbY425+Zh00g==",
```

6. Now `npm start` works, and so does `curl localhost:3000/health` in another terminal.

**This lab has no internet.** It keeps a local copy of the npm files for every package this course uses, and npm is
set to use only that copy. On your own machine, the same command downloads from the registry. Ask for something the
lab does not have, such as Express 4, and npm says so at once instead of waiting:

```text
npm error code ENOTCACHED
npm error request to https://registry.npmjs.org/array-flatten failed: cache mode is 'only-if-cached' but no cached response is available.
```

(`array-flatten` is one of Express 4's helpers.) Your `package.json` stays as it was.

The usual slip: **running npm install in the wrong folder**, such as `/workspace`. npm then makes a new `package.json`
and `node_modules` there, and Check says `express is not in dependencies yet`. Delete the stray folder's files if you
like, `cd` into the chapter's folder and install again.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why do teams commit `package-lock.json` to Git, but not `node_modules/`?
:::
- [ ] Git cannot store `node_modules`
- [x] The lockfile is small and lets anyone reinstall the exact same set; `node_modules` is large and can always be rebuilt from it
- [ ] `node_modules` is secret
:::explain
`node_modules/` goes in `.gitignore` (Git without fear, chapter 13). After a clone, `npm install` rebuilds it exactly
from the lockfile: here, `added 65 packages in 300ms`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which range accepts Express 5.4.0 but not 6.0.0?
:::
- [x] `^5.3.0`
- [ ] `~5.3.0`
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

**Updates.** `npm outdated` lists packages with newer versions; `npm update` moves them within their ranges. Read a
package's changelog before a major update.

**The supply chain.** Every dependency is code from strangers that runs with your app's permissions. Teams keep the
list short, prefer well-maintained packages, check `npm audit` for known security problems, and keep the lockfile, so
nothing changes without a commit. left-pad was about availability; later incidents involved packages taken over by
attackers, which is why the lockfile's integrity fingerprints matter.

**ES modules.** Adding `"type": "module"` to `package.json` makes `.js` files use `import` and `export` instead of
`require` (JavaScript from zero, chapter 12). Express works either way; this course uses `require`, as Express's own
guide does.
:::

:::step{type=recap}
You can now:

- explain packages, the npm registry, `node_modules/`, dependencies and the lockfile;
- read and edit `package.json`, and run commands with `npm start` and `npm run NAME`;
- install a package with `npm install name@version`, and see the tree with `npm ls`;
- read version numbers (MAJOR.MINOR.PATCH) and ranges (`^`, `~`, exact).

Next, chapter 4: routes with parameters, and creating a hive with POST.
:::
