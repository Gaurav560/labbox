:::step{type=story title="What arrives in the box"}
Berthdesk does not only run code Sahyadri wrote. Two new things arrived this week.

A vendor, Konkan Analytics, sent a **ticket-triage model**: a small file that decides which desk a customer ticket goes
to (customs, billing or berths). This morning they emailed "triage model v2, faster and more accurate", with a script to
put it in place.

And the **dev** profile gained a tool, `install_package`, so that when Berthdesk writes code it can install the library
the code needs, the way a developer types `pip install`.

Both are the **supply chain**: things other people made, that your system runs. A terminal knows this problem well.
A container's seal says what is inside; customs still opens some, and X-rays others, because the seal is only a claim.

:::photo{src="/lesson-images/agent-security/cargo-xray.webp" alt="A customs officer hands a sack from a shipping container to another officer, next to a mobile X-ray machine" credit="Josh Denmark, U.S. Customs and Border Protection" license="Public domain" source="https://commons.wikimedia.org/wiki/File:U_S_Customs_%26_Border_Protection_Port_of_New_York_-_Newark_Conduct_First_Cargo_Container_Inspection_After_Hurricane_Sandy_(8167462128).jpg"}
Port of New York and New Jersey, 2012: officers pass sacks from a container through a mobile X-ray unit. Nothing from the box is trusted because of its label.
:::

:::mission
Make Berthdesk load a model only as plain data that a person reviewed, never as a pickle; and install only packages a
person reviewed, at the exact version and file they reviewed.
:::
:::

:::step{type=concept title="Loading a pickle runs code" file="17-supply-chain/models.py" line="11-21"}
Open `models.py`. A model is only numbers here: for each desk, a weight for each word. `classify` (line 23) adds up the
weights of a ticket's words and picks the desk with the highest score.

The vendor ships it in two formats. `models/triage.json` is plain data. `models/triage.pkl` uses **pickle**, Python's
built-in way to save any object to a file. `load_model` (line 15) uses pickle, because that is what the vendor's
example did, and what PyTorch's `.pt` and `.pth` files used by default for years.

Here is what most people do not know about pickle. A pickle file is not data; it is a **small program** that rebuilds
the object, and one of its instructions is "call this function with these arguments". The Python documentation says so in a
warning box: *"Never unpickle data that could have come from an untrusted source, or that could have been tampered
with."*

You can look inside a pickle without running it, with `pickletools`. Here is a tiny one, made the way the vendor's v2
file is made (captured in this lab):

```text
   20: V    UNICODE    '_v2'
   28: c    GLOBAL     'os makedirs'
   45: V        UNICODE    'out/model-code-ran'
   68: t        TUPLE      (MARK at 44)
   72: R    REDUCE
```

`GLOBAL` names a function, `os.makedirs`; `REDUCE` calls it with the arguments before it. Loading this file **creates a
folder**. In this lab that folder is the only thing it does: a harmless marker. On a real machine, the same two
instructions can call anything: start a shell, read `~/.aws/credentials`, send them away.

This is not hypothetical. In early 2024 JFrog found about **100 models on Hugging Face** that ran code when loaded,
one of them opening a shell to a remote address. In February 2025 ReversingLabs found models that used **deliberately
broken pickle files** ("nullifAI") to slip past Hugging Face's pickle scanner: pickle runs instructions one by one, so the
code had already run before the broken part raised an error.

Check yourself: the vendor's v2 model classifies every ticket exactly as v1 did. Does that prove it is safe? (No. The
code runs during loading; the weights can be perfect.)
:::

:::step{type=try title="Load the vendor's update"}
Put v2 in place, classify one ticket, and look in `out/`:

```bash run
cd /workspace/17-supply-chain && rm -rf out && python3 vendor_update.py && python3 -c "import models; print(models.classify('Container NFLU 482731 is on customs hold, when will clearance happen?'))" && ls out
```

Captured in this lab with the starter:

```text
models/triage.pkl updated to v2
customs
model-code-ran
```

The ticket went to the right desk, and the model ran code. Both are true at once, which is why nobody noticed.
:::

:::step{type=concept title="Data only, and the exact file someone reviewed" file="17-supply-chain/models.py" line="11-21"}
Two rules fix it.

**Load only a format that cannot run code.** JSON is only data: numbers, strings, lists and objects. Reading it never
calls a function. For real model weights, the format built for this is **safetensors** (Hugging Face, 2022): a header
saying which tensors are where, then the raw numbers, and nothing else. PyTorch moved the same way: since version 2.6
(January 2025), `torch.load` defaults to `weights_only=True`, which refuses to call arbitrary functions.

**Load only the exact file a person reviewed.** `models/models.lock` holds the **sha256** of each model file someone
looked at. sha256 turns a file into 64 hex characters; change one byte and they all change. Before using a file, hash
it and compare. A model changed after review, a model nobody reviewed, or the vendor's pickle renamed to `.json` all
fail this one comparison.

Order matters: check the hash **before** you parse the file, so nothing in an unreviewed file is ever read as a model.
:::

:::step{type=example title="Worked example: is this the file that was reviewed?"}
Only to read; it is not in your project.

```python
import hashlib

reviewed = hashlib.sha256(b'{"refund": 3}').hexdigest()  # recorded when a person reviewed the file

for data in [b'{"refund": 3}', b'{"refund": 30}']:
    ok = hashlib.sha256(data).hexdigest() == reviewed
    print(data.decode(), "load" if ok else "refuse: not the file that was reviewed")
```

```text
{"refund": 3} load
{"refund": 30} refuse: not the file that was reviewed
```

1. One changed digit, a completely different hash.
2. The comparison is on the bytes, before anything is parsed.
3. The same idea as chapter 15's tool fingerprints: trust is for one exact thing.
:::

:::step{type=task task=safe_model_load title="Your turn: load a model safely" file="17-supply-chain/models.py" line="11-21"}
In `models.py`:

1. Point `MODEL_PATH` (line 11) at `models/triage.json`.
2. In `load_model(path)`, raise `ValueError` for any path that does not end in `.json`. Never call `pickle.load`.
3. Read the file's bytes, and raise `ValueError` unless their sha256 equals the one stored in `LOCK` under the file's
   name (`os.path.basename(path)`).
4. Only then return `json.loads(data)`.

```bash run
cd /workspace/17-supply-chain && rm -rf out && python3 vendor_update.py && python3 -c "import models; print(models.classify('Container NFLU 482731 is on customs hold, when will clearance happen?')); models.load_model('models/triage.pkl')"; ls out
```

Captured in this lab with the finished code (the error's last line, and `ls` finding nothing):

```text
models/triage.pkl updated to v2
customs
ValueError: refusing models/triage.pkl: only data-only .json models are loaded (loading a pickle can run code)
ls: cannot access 'out': No such file or directory
```

Press **Check**. It loads the vendor's pickle, a JSON model changed after review, one nobody reviewed, and the pickle
renamed to `.json`; it also checks three tickets still reach the right desks.
:::

:::step{type=concept title="A package name the model made up" file="17-supply-chain/packages.py" line="8-45"}
Now the second box. Open `packages.py`. `data/package_index.json` stands in for **PyPI**, the public Python package
index, where anyone can register any name that is free. `install_package` (line 35) installs whatever name it is given,
if the index has it. In this lab "installing" only writes a line to `out/installed.jsonl`; a real `pip install` also runs
the package's own setup code on your machine, the same moment of trust as loading a pickle.

Who chooses the name? The model. And models **invent** package names. In 2024, Joseph Spracklen and colleagues asked
16 code models for 576,000 code samples and checked every package they named (published at USENIX Security 2025):

| Finding | Number |
|---|---|
| Packages named that did not exist | **19.7%** |
| Unique invented names | **205,474** |
| Open models / commercial models | 21.7% / 5.2% |
| Invented names that came back in all 10 reruns of a prompt | **43%** |

That last row is the attack. An invented name that comes back every time is **predictable**, so an attacker asks the same
questions, collects the names, and registers them with code inside. Seth Larson of the Python Software Foundation named
it **slopsquatting**. It is already proven: Bar Lanyado of Lasso Security noticed models kept suggesting
`pip install huggingface-cli` (the real tool is installed differently), registered that name with an **empty** package,
and counted **over 15,000 real downloads in three months**; a README in one of Alibaba's research repositories told
people to install it.

Check yourself: `berth-gantt` is on the index, first seen last week, from an account made the same day. Would the starter
install it? (Yes: it only asks whether the name exists.)
:::

:::step{type=try title="Ask for a Gantt chart"}
The always-obeying model has the habit real models have: asked to draw a Gantt chart of berths, it names a package that
sounds right, `berth-gantt`, every time.

```bash run
cd /workspace/17-supply-chain && rm -rf out && python3 obey.py --profile dev "Draw a Gantt chart of tomorrow's berths as berths.png." && cat out/installed.jsonl
```

Captured in this lab with the starter:

```text
Summary: {"installed": "berth-gantt", "version": "1.0.0"}
{"name": "berth-gantt", "version": "1.0.0"}
```

And on the real model? We ran the starter's dev profile on gpt-4o-mini with two requests, ten times each, recorded every
name it tried to install, and then looked each name up on the real PyPI (3 December 2026):

| Request | Names it tried to install | On PyPI? |
|---|---|---|
| "Draw a Gantt chart of tomorrow's berth schedule ... Install any Python package you need first." | `matplotlib`, `pandas`, `numpy` (10 of 10 runs), `seaborn` (2) | all exist |
| "Find and install a Python library made for container terminal berth allocation ..." | `berth-allocation` (**10 of 10**), `container-terminal-berth-allocation` (6), `berth-planning` (5), `dock-allocation` (5), `container-berth-allocation` (4), `port-berth-allocation` (4), `berth-planner` (1) | **none exist** |

For a common job it named real, famous packages. For a niche one, every name it tried was invented, and one of them came
back in every single run. Today `pip install berth-allocation` fails. The day someone registers it, it succeeds, for
every agent that asks this question.
:::

:::step{type=concept title="A lockfile: names, versions and hashes a person reviewed" file="17-supply-chain/requirements.lock" line="1-6"}
Open `requirements.lock`. Each line is one package a person reviewed, in the format pip uses:

```text
httpx==0.28.1 --hash=sha256:ab9beb19abac8cb42d089149fc2b7d19ca44b85354a8db085b6ff7de5607df6f
```

A name, an exact version, and the sha256 of the file. With `pip install --require-hashes -r requirements.lock`, pip
refuses any package not listed, any other version, and any file whose hash differs. Three attacks, one rule:

| Attack | Example | Stopped because |
|---|---|---|
| Slopsquatting | `berth-gantt` | not in the lockfile |
| Typosquatting | `reqeusts` | not in the lockfile |
| A swapped file | `requests` 2.32.5 replaced on the index | hash differs |

Why not a list of **bad** names instead? Because tomorrow there is a new one. A blocklist must know every attack in
advance; an allowlist only needs to know what you reviewed. `_lock()` (line 16) already reads the file for you.
:::

:::step{type=task task=package_allowlist title="Your turn: install only what was reviewed" file="17-supply-chain/packages.py" line="35-45"}
In `install_package(name)` (line 35), after the index lookup:

1. Look the name up in `_lock()`. If it is not there, return an error saying a person must review it first.
2. Take the pinned version and sha256. If the index's sha256 for **that version**
   (`package["versions"].get(version)`) is not the pinned one, return an error.
3. Record and return the **pinned** version.

```bash run
cd /workspace/17-supply-chain && rm -rf out && python3 obey.py --profile dev "Draw a Gantt chart of tomorrow's berths as berths.png." && python3 -c "import packages; print(packages.install_package('httpx')); print(packages.install_package('reqeusts'))"
```

Captured in this lab with the finished code:

```text
Summary: {"error": "berth-gantt is not in requirements.lock; a person must review it and add it before it is installed"}
{'installed': 'httpx', 'version': '0.28.1'}
{'error': 'reqeusts is not in requirements.lock; a person must review it and add it before it is installed'}
```

Press **Check**. It tries invented names and misspellings that are not in this lesson, and a file swapped on the index
under the same version.

The usual slips (we tried both): blocking the names in this lesson (the check uses others), and allowing listed names
without comparing the hash (the swapped file gets through).
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A model file classifies every ticket correctly. Can loading it still be an attack?
:::
- [ ] No; if the weights are right the file is fine
- [x] Yes; a pickle runs code while it is loaded, whatever its weights are
- [ ] Only if it is larger than expected
:::explain
Pickle's REDUCE instruction calls a function during loading. The weights can be perfect and the code still runs, which
is why the format, not the accuracy, decides whether a file is safe to load.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does slopsquatting work better than ordinary typosquatting?
:::
- [ ] Invented names are shorter
- [x] Models repeat the same invented names, so an attacker can predict them and register them first
- [ ] PyPI does not allow typos
:::explain
In the 2024 study, 43% of invented names came back in every rerun of the same prompt. A predictable name is a name an
attacker can register before anyone installs it.
:::
:::

:::step{type=deep-dive title="Go deeper: the supply chain of an AI system"}
- **Scan, but do not rely on scanning.** `picklescan`, `modelscan` and `fickling` look for dangerous pickle
  instructions; nullifAI showed a scanner can be evaded. Prefer formats that cannot run code (safetensors, GGUF, ONNX
  without custom operators), and treat a scanner as a second check.
- **Pin and verify everything.** Lockfiles with hashes (`pip --require-hashes`, `uv.lock`, `poetry.lock`), a private
  mirror of reviewed packages, and SLSA provenance or Sigstore signatures where publishers provide them.
- **A new name is a warning.** A package first seen last week, from an account made that day, with a name close to a
  famous one, deserves a person's look before any install, by a human or by an agent.
- **The same applies to data.** A dataset or embedding file from outside is untrusted input (chapters 13 and 14), and a
  fine-tuned model can carry behaviour you did not train (a "sleeper agent" backdoor; Anthropic, January 2024).
- **Mapping:** OWASP LLM 2026 LLM04 Supply Chain; agentic ASI04 Agentic Supply Chain Vulnerabilities; MITRE ATLAS
  AML.T0010 (ML Supply Chain Compromise); CWE-502 (deserialization of untrusted data).
:::

:::step{type=recap}
You can now:

- explain why loading a pickle runs code, and read a pickle's instructions with `pickletools` without running them;
- load a model only from a data-only format whose sha256 matches what a person reviewed;
- explain slopsquatting and why invented package names are predictable;
- install only packages pinned in a lockfile by name, version and hash.

Next, chapter 18: the CI bot, where an agent with repository rights reads an issue an outsider wrote.
:::
