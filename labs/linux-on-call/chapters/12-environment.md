:::step{type=story title="command not found"}
The previous engineer left Tara a handy little command, `tara-status`, which prints the state of the dishes in one line.
Anjali types it every morning on her laptop. You type it on the server:

```bash run
cd /workspace/12-environment
tara-status
```

```text
bash: tara-status: command not found
```

The program is right there, in `bin/`. So why can the shell not find it? And a second puzzle: the observatory's app
should listen on port 8080 on the server, but on 9000 on Anjali's laptop, where 8080 is busy. Changing the code for
each machine would be silly.

Both answers live in the **environment**: a set of named values that every process carries with it, and passes on to
the programs it starts. One of them, **PATH**, decides where the shell looks for commands. Others carry settings, like
which port to use.

Before search engines, finding a number meant a telephone directory, and a city had several: you looked in one, then
the next, in a fixed order, until the name turned up. The shell finds commands the same way, through a list of
folders, in order.

:::photo{src="/lesson-images/linux/telephone-directories.webp" alt="An open telephone directory lying on a carpet, its pages full of names and numbers in small print" credit="Tomasz Sienicki" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:Telefonbog_ubt-1.JPG"}
A telephone directory: thousands of names, searched in order.
:::

:::mission
Make the start script read its settings from the environment, and make tara-status work as a command from any folder.
:::
:::

:::step{type=concept title="Environment variables"}
An **environment variable** is a name with a value, carried by a process. Some are set for you:

```bash run
echo $HOME
echo $SHELL
```

```text
/home/learner
/bin/bash
```

`printenv` (or `env`) lists them all. One of them is very long, so `cut` keeps only the first 60 characters of each line:

```bash run
printenv | sort | cut -c1-60
```

```text
DEBIAN_FRONTEND=noninteractive
HOME=/home/learner
HOSTNAME=linux-on-call
LANG=C.UTF-8
LESSCLOSE=/usr/bin/lesspipe %s %s
LESSOPEN=| /usr/bin/lesspipe %s
LS_COLORS=rs=0:di=01;34:ln=01;36:mh=00:pi=40;33:so=01;35:do=
OLDPWD=/workspace
PAGER=less
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin
PS1=\[\e]0;\u@\h: \w\a\]${debian_chroot:+($debian_chroot)}\[
PWD=/workspace/12-environment
SHLVL=1
TERM=xterm-256color
_=/usr/bin/printenv
```

By habit their names are in capitals. You need only a few of them: `HOME` is your home folder, `HOSTNAME` the machine's name,
`LANG` the language and character set, `PWD` the folder you are in, `OLDPWD` the one before (where `cd -` goes), and `PAGER`
the program that long text opens in (chapter 3). `PS1` is your prompt, and `LS_COLORS` tells `ls` which colours to use. `PATH` gets a step of its own.

One you will see in many tutorials is missing here: `USER`. On a normal server it holds your user name, set by the
program that logs you in. This lab's terminal starts bash directly, without that program, so `echo $USER` prints an empty
line. `whoami` asks the system instead, and always works: `learner`. A useful lesson in itself: a script should not
depend on a variable that might not be set (chapter 10's `set -u` would stop it).

The important rule: a variable you set in the shell stays **in the shell**, until you **export** it. Exported variables
are copied into every program the shell starts. `bash -c '...'` starts such a program: a new, child bash that runs one
command. Ask it what it sees, before `export` and after it:

```bash run
colour=blue
bash -c 'echo "child sees: [$colour]"'
export colour
bash -c 'echo "child sees: [$colour]"'
```

```text
child sees: []
child sees: [blue]
```

(The single quotes matter: with double quotes, your own shell would fill in `$colour` before the child ever starts.) Copies
only travel **down**, to children. A child can change its own copy, never its parent's:

```bash run
export colour=blue
bash -c 'colour=red; echo "child has: [$colour]"'
echo "here it is still: [$colour]"
```

```text
child has: [red]
here it is still: [blue]
```

For one command only, put the setting in front of it, as you did in chapter 10. It is exported to that command, and the
shell itself is unchanged:

```bash run
PORT=9000 bash -c 'echo "port is $PORT"'
echo "here PORT is [$PORT]"
```

```text
port is 9000
here PORT is []
```

:::diagram{name="linux-env"}
Exported variables are copied from parent to child. The child gets its own copy; changes never travel back up.
:::

**Check yourself:** you set `NAME=tara` and run a script that prints `$NAME`. It prints nothing. Why? (`NAME` was not
exported, so the script, a child process, never got a copy.)
:::

:::step{type=example title="Worked example: defaults"}
A program that reads its settings from the environment needs a sensible value when a setting is missing.
`${NAME:-default}` gives the variable's value, or the default when it is unset or empty. Here is how a program could decide
how much to write in its log:

```bash run
unset LOG_LEVEL
echo "log level: ${LOG_LEVEL:-info}"
LOG_LEVEL=debug
echo "log level: ${LOG_LEVEL:-info}"
```

```text
log level: info
log level: debug
```

1. `unset LOG_LEVEL` removed the variable (if there was one), so `${LOG_LEVEL:-info}` gave the default.
2. With `LOG_LEVEL=debug`, the real value won. The default is only a stand-in: it changes nothing in the variable.

This is how almost every modern app is configured. The same code runs everywhere; each machine just sets different
variables: `PORT=8080 APP_ENV=production` on the server, nothing at all on a laptop, where the defaults apply.
Passwords travel the same way, so they never have to be written into the code.

This chapter's `start.sh` does not start anything yet. It only prints what it would do, and that line is yours to write.
:::

:::step{type=task task=env_defaults title="Your turn: settings with defaults" file="12-environment/start.sh" line="6"}
Finish `start.sh` in `/workspace/12-environment` so that it prints exactly this line:

```text
Starting Tara on port PORT in APP_ENV mode
```

In place of `PORT` and `APP_ENV` come the values of those two variables. When `PORT` is not set, the port is `8080`. When
`APP_ENV` is not set, the mode is `development`. Each has its own default, so one can be set without the other. Try it:

```bash run
cd /workspace/12-environment
bash start.sh
PORT=9000 bash start.sh
APP_ENV=production bash start.sh
```

You are done when these print port 8080 in development mode, port 9000 in development mode, and port 8080 in production mode.
Press **Check**, which tries four combinations.

The usual slips, each one tried against the check:

- Single quotes around the line. Then nothing is filled in, and the script prints the dollar signs and brackets themselves
  (chapter 10: single quotes take everything literally).
- `PORT=8080` on a line of its own at the top. That throws away the value from outside, and `PORT=9000` has no effect any
  more.
:::

:::step{type=concept title="PATH: where commands come from"}
When you type a command without a `/` in it, the shell looks for a program with that name in a list of folders, in
order, and runs the first one it finds. The list is the variable **PATH**, folders separated by colons:

```bash run
echo "$PATH" | tr ':' '\n'
```

```text
/usr/local/sbin
/usr/local/bin
/usr/sbin
/usr/bin
/sbin
/bin
```

(`tr ':' '\n'` puts each folder on its own line.) `which` shows where a command was found:

```bash run
which ls python3 bash
```

```text
/usr/bin/ls
/usr/bin/python3
/usr/bin/bash
```

This chapter's `bin` folder is not in the list, so `tara-status` is "not found". And there is a second problem. With a `/` in
the name the shell does not search at all, it runs exactly that file:

```bash run
cd /workspace/12-environment
bin/tara-status
ls -l bin
```

```text
bash: bin/tara-status: Permission denied
total 4
-rw-r--r-- 1 learner learner 80 Dec 23 20:57 tara-status
```

No `x`. A command must be **on the PATH** and **executable** (chapter 7).

To add a folder, put it in front of the existing PATH, and keep everything else:

```bash
export PATH="/some/folder:$PATH"
```

Read it from the right: take the old list, put `/some/folder` and a colon in front, and store the result as the new list.
Never replace PATH completely. This is what happens when you do. (The round brackets run it in a second shell, so your own
PATH stays as it is.)

```bash run
( PATH=/nothing; ls )
```

```text
bash: ls: command not found
```

`ls` is still on the disk. The shell just does not look there any more, and the same goes for every other command. If this ever
happens in your own terminal, close it and open a new one: PATH is back to normal.

**Making it stick.** A setting typed in the terminal lasts until the terminal closes. The lines of `~/.bashrc` run every
time a new interactive bash starts, so that is where your own `export PATH=...` goes. The aliases you met in chapter 1 are
set there too:

```bash run
grep 'alias l' ~/.bashrc
```

```text
    alias ls='ls --color=auto'
alias ll='ls -alF'
alias la='ls -A'
alias l='ls -CF'
```

(So `ll` works in your terminal: try it.) To load settings from a file into **the current shell**, use `source file` (or
`. file`). Plain `bash file` would run it in a child, whose changes vanish when it ends.
:::

:::step{type=predict title="Guess first"}
:::question
`env.sh` contains `export PATH="$HOME/tools:$PATH"`. You run `bash env.sh`. Is `~/tools` on your PATH afterwards?
:::
- [ ] Yes: `export` hands the new PATH back to your terminal
- [ ] Yes, but only in the terminals that you open from now on
- [x] No: it changed in a child process, and that has ended
:::explain
`source env.sh` runs the lines in your current shell, so the change stays. That is why such files say "source me".
:::
:::

:::step{type=task task=path_tool title="Your turn: tara-status as a command" file="12-environment/env.sh" line="3"}
Make `tara-status` a command that works from any folder. In `/workspace/12-environment`:

1. Make `bin/tara-status` executable.
2. Write one line in `env.sh` that puts this chapter's `bin` folder, by its **full path**, in front of your PATH, and keeps
   the rest of the list.

Then load the file into your shell, go somewhere else, and try it:

```bash run
cd /workspace/12-environment
source env.sh
cd /
tara-status
ls
```

You are done when `tara-status` answers from `/`, and `ls` still works. Press **Check**.

The usual slips, each one tried against the check:

- A relative path, `bin` instead of the full path. It works only while you stand in `12-environment`: after `cd /`, the word
  `bin` means the folder `/bin`, and there is no `tara-status` in there.
- Only the new folder, without the old list behind it. Then `tara-status` works, and even `ls` is not found.
- Spaces around the `=`. Bash answers "not a valid identifier", and nothing changes.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `${APP_ENV:-development}` give when `APP_ENV=production`?
:::
- [x] `production`
- [ ] `development`
- [ ] `productiondevelopment`
:::explain
The default is used only when the variable is unset or empty. A real value always wins.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Two folders on your PATH both contain a program called `report`. Which one runs?
:::
- [x] The one whose folder comes first in PATH
- [ ] The one that was changed last, so the newest version
- [ ] Neither: bash says that the name is not unique
:::explain
The shell stops at the first match. `which -a report` lists every match, in the order the shell would find them. That
is also why your own folder goes at the **front**: your version wins.
:::
:::

:::step{type=deep-dive title="Go deeper: configuration in the environment"}
**The twelve-factor app.** In 2011 engineers at Heroku wrote down twelve rules for apps that run well in the cloud.
Factor three: **store configuration in the environment**. Code stays the same everywhere; ports, database addresses and
passwords come from environment variables. Docker, Kubernetes and every cloud platform follow it.

**.env files.** Many projects keep variables in a file called `.env`, loaded at start. Never commit it to Git: it is where
secrets live.

**Seeing a process's environment.** On Linux, `/proc/PID/environ` holds the environment that a process was started with. The
entries are separated by zero bytes, which `tr` can turn into new lines. `$$` is the process id of your own shell:

```bash run
tr '\0' '\n' < /proc/$$/environ | head -3
```

```text
HOSTNAME=linux-on-call
HOME=/home/learner
PAGER=less
```

That is also why secrets in environment variables are visible to root, and to the same user's other processes. Environment
variables are convenient, not a vault.

**Aliases of your own.** `alias ports='ss -ltn'` makes a short name for a longer command, until the terminal closes; in
`~/.bashrc` it stays. `type ports` shows what it really runs. Aliases are for typing, in your terminal; scripts should use
full commands.

**Login and non-login shells.** A shell started at login reads `~/.profile`; a new terminal window reads `~/.bashrc`. On
Ubuntu, `~/.profile` also reads `~/.bashrc`, so putting your settings in `~/.bashrc` covers both.
:::

:::step{type=recap}
You can now:

- list environment variables with `printenv`, and explain `export`, and why copies only travel down to children;
- set a variable for one command (`PORT=9000 cmd`) and give defaults with `${NAME:-default}`;
- explain how PATH finds commands, use `which`, and add a folder to the front of PATH without breaking it;
- tell `source file` from `bash file`, and know where settings that should last belong (`~/.bashrc`).

Next, chapter 13: networking, from IP addresses and ports to talking to the observatory's app over HTTP.

:::photo{src="/lesson-images/linux/linux-12-notes.webp" alt="Handwritten notes about the environment: export: copies go down to children; PORT=9000 cmd; $&#123;PORT:-8080&#125; = default; PATH: folders searched in order; source file, not bash file" ai="true"}
One page of notes for this chapter.
:::
:::
