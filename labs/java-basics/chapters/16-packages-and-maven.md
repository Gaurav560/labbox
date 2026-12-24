:::step{type=story title="How does a program with ten thousand files stay tidy?"}
Shelf has grown chapter by chapter, but each folder is still a little pile of files with no names for its
neighbourhoods. Real Java programs are huge: a bank's code can have ten thousand classes, and some of them are
bound to be called `Account` or `Report`. How does Java know which `Report` you mean?

Shipping had the same problem, and solved it with one idea: the **standard container**. Every box is the same shape,
labelled with where it goes, so any crane and any ship can handle any cargo. Packages give classes an address; a jar
is the box they travel in.

:::photo{src="/lesson-images/java/container-ship.webp" alt="A large blue container ship loaded with stacked shipping containers, beside cranes at a port" credit="Petar Milošević" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:MAERSK_HANOI_Container_Ship_(Port_Koper_SIKOP,_2023).jpg"}
A container ship at the port of Koper. Every box has the same shape and a label saying where it goes, so any crane can move any box: the idea behind packages (the label) and jars (the box).
:::

The answer has three parts, and every professional Java project uses all three:

- **packages** give every class a full name, like a postal address;
- **jar files** pack a whole program into one file you can hand to someone;
- **Maven** builds it all with one command, and fetches other people's libraries for you.

Today Shelf becomes a real project, with the same folder layout that Spring Boot and most Java projects in the world
use.

:::mission
Move `Catalog` into its own package so the project builds, then make the jar start with a plain `java -jar`.
:::
:::

:::step{type=concept title="A package is a class's address" file="16-packages-and-maven/src/main/java/shelf/App.java" line="2-8"}
Open `src/main/java/shelf/App.java`:

```java
package shelf;

import shelf.catalog.Catalog;

public class App {
    public static void main(String[] args) {
        Catalog catalog = new Catalog();
```

- `package shelf;` is the first line of code: this class lives in the package `shelf`. Its full name is
  `shelf.App`.
- `import shelf.catalog.Catalog;` says: when I write `Catalog`, I mean the one in the package `shelf.catalog`.
  You have used `import java.util.Arrays;` since chapter 8, and that was exactly this: `Arrays` lives in the package
  `java.util`.

And here is the rule every Java project keeps: **the folders spell the package**, one folder per dot.

| Full class name | File |
|---|---|
| `shelf.App` | `src/main/java/shelf/App.java` |
| `shelf.catalog.Catalog` | `src/main/java/shelf/catalog/Catalog.java` |
| `java.util.List` | inside Java itself, in `java/util/` |

Why folders? Because that is how Java finds a class. When `App` asks for `shelf.catalog.Catalog`, Java turns the dots
into folders and looks for `Catalog` inside `shelf/catalog/`. Compiled classes always lie in folders like these. The
source files belong in the same ones, because everybody looks there: Maven, your editor, and the next developer.

Big companies start their packages with their web address backwards (`com.google...`, `org.apache...`), so two
companies never pick the same full name by accident.

And the two classes called `Report`? One file can use both. Import one of them, and write the full name of the other:
`shelf.reports.Report june = new shelf.reports.Report();`. So Java never has to guess.
:::

:::step{type=try title="A build that cannot find a package"}
Maven is already installed. Build the project:

```bash run
cd /workspace/16-packages-and-maven && mvn -o -q package
```

```text
[ERROR] COMPILATION ERROR : 
[ERROR] /workspace/16-packages-and-maven/src/main/java/shelf/App.java:[4,21] package shelf.catalog does not exist
[ERROR] /workspace/16-packages-and-maven/src/main/java/shelf/App.java:[8,9] cannot find symbol
  symbol:   class Catalog
  location: class shelf.App
[ERROR] /workspace/16-packages-and-maven/src/main/java/shelf/App.java:[8,31] cannot find symbol
  symbol:   class Catalog
  location: class shelf.App
```

(Line 8 has `Catalog` twice, `Catalog catalog = new Catalog();`, so it is reported at columns 9 and 31. More
lines follow, ending with Maven's advice on how to see more detail.)

Read it the way chapter 1 taught: file `App.java`, line 4, column 21, `package shelf.catalog does not exist`. `App`
imports `shelf.catalog.Catalog`, but `Catalog.java` sits loose in `src/main/java/` with no package at all.

`-o` means **offline**: do not go to the internet. Everything this project needs is already stored on this lab
machine, so the build is quick and works even without a connection. `-q` (quiet) shows only problems.
:::

:::step{type=example title="Worked example: moving a class into a package"}
Say a class `Report.java` sits loose in `src/main/java/` and should live in the package `shelf.reports`. (Only to read:
your project has no `Report.java`.) That takes two changes. First, the file moves:

```bash
mkdir -p src/main/java/shelf/reports
mv src/main/java/Report.java src/main/java/shelf/reports/
```

Second, the first code line of `Report.java` says the package:

```java
package shelf.reports;
```

1. `mkdir -p` makes the folders, and the parents too if they are missing.
2. `mv` moves the file. The folder now spells `shelf/reports`.
3. The `package` line says the same as the folders, with dots. The two belong together. With the folder but no line, the
   build fails: Java looks in the right place and finds a file that does not say who it is. With the line but no move,
   this build works, because Maven hands every file under `src/main/java` to the compiler. But now the file lies where
   nobody looks for it, and the next developer searches in vain.

A class used from another package must also be `public`, and so must every method that the other package calls. In
`Catalog` they already are.
:::

:::step{type=task task=package_catalog title="Your turn: Catalog moves into shelf.catalog"}
Put `Catalog` into the package `shelf.catalog`:

- move `src/main/java/Catalog.java` into `src/main/java/shelf/catalog/`;
- give it the right `package` line at the top.

Then build again:

```bash run
cd /workspace/16-packages-and-maven && mvn -o -q package && ls target
```

```text
classes  generated-sources  maven-archiver  maven-status  shelf.jar
```

No `ERROR` lines, and `target` now holds `shelf.jar` and a `classes` folder. (The other folders are Maven's own
bookkeeping.) Then press **Check**.

The usual slip: moving the file, but forgetting the `package` line. Then Maven starts with these two errors:

```text
[ERROR] /workspace/16-packages-and-maven/src/main/java/shelf/catalog/Catalog.java:[6,8] duplicate class: Catalog
[ERROR] /workspace/16-packages-and-maven/src/main/java/shelf/App.java:[4,21] cannot access shelf.catalog.Catalog
  bad source file: /workspace/16-packages-and-maven/src/main/java/shelf/catalog/Catalog.java
    file does not contain class shelf.catalog.Catalog
```

Do not search for a second `Catalog`: there is none. `duplicate class` means that Java met the same file twice, once in
Maven's list of files, and once more when it looked for `shelf.catalog.Catalog` in the folder `shelf/catalog`. The last
line names the real trouble. Java found the file in the right folder, but the file does not say that it is
`shelf.catalog.Catalog`. One `package` line repairs both errors.

The other slip is the line without the move. That one builds, and Check still asks you to move the file.
:::

:::step{type=concept title="Maven: one command, a standard layout"}
Before Maven (its 1.0 came out in 2004), most Java projects had a build script of their own, and a new developer had to
learn it before changing anything. Maven's idea was **convention**: put your files where everyone puts them, and one
command builds anything.

| Where | What |
|---|---|
| `pom.xml` | the project's description: its name, Java version, libraries and plugins |
| `src/main/java/` | your code, in package folders |
| `src/test/java/` | tests (chapter 18) |
| `target/` | everything Maven makes; delete it any time |

The letters `pom` stand for Project Object Model. Many Spring Boot projects are Maven projects with exactly this layout.
Maven also fetches libraries for you, and Shelf gets its first one at the end of this chapter.

`mvn package` runs a fixed series of **phases** in order: compile the code, run the tests, then package the result
into a jar. Each phase has a helper, called a **plugin**: one compiles, one runs the tests, one makes the jar. The
`pom.xml` gives them fixed versions, so the build does the same on every computer.

(Maven is a Yiddish word. Its makers translate it as "accumulator of knowledge".)
:::

:::step{type=try title="What is inside a jar?"}
A jar (Java ARchive) is really a zip file of `.class` files. Look inside:

```bash run
cd /workspace/16-packages-and-maven && jar tf target/shelf.jar
```

```text
META-INF/
META-INF/MANIFEST.MF
shelf/
shelf/catalog/
META-INF/maven/
META-INF/maven/com.labbox/
META-INF/maven/com.labbox/shelf/
shelf/App.class
shelf/catalog/Catalog.class
META-INF/maven/com.labbox/shelf/pom.xml
META-INF/maven/com.labbox/shelf/pom.properties
```

(Your lines may come in another order.) The package folders again, now holding compiled classes. Run the program from
the compiled classes by its full name:

```bash run
cd /workspace/16-packages-and-maven && java -cp target/classes shelf.App
```

```text
Shelf 1.0: 2 books
```

Now try the way people expect to start a program they were given:

```bash run
cd /workspace/16-packages-and-maven && java -jar target/shelf.jar
```

```text
no main manifest attribute, in target/shelf.jar
```

The jar holds two classes, and `java -jar` has no idea which one has the `main` to start.
:::

:::step{type=predict title="Guess first"}
:::question
`MANIFEST.MF` is a small text file inside every jar. A shop has packed its program into a jar. The `main` method is in the
class `Till`, in the package `shop.checkout`. Which line in the manifest lets `java -jar` start it?
:::
- [x] `Main-Class: shop.checkout.Till`
- [ ] `Main-Class: shop/checkout/Till.java`
- [ ] `Main-Class: Till.main(String[] args)`
:::explain
The manifest names the class that has `main`, by its full name: the package, a dot, and the class. It is not a path, so it
has no slashes and no `.java`. And the word `main` is not needed: Java always starts a program there.
:::
:::

:::step{type=task task=runnable_jar title="Your turn: a jar that starts by itself" file="16-packages-and-maven/pom.xml" line="28"}
In `pom.xml`, the `maven-jar-plugin` writes the manifest, and its `<mainClass>` is empty. Fill it in, so that

```bash run
cd /workspace/16-packages-and-maven && mvn -o -q package && java -jar target/shelf.jar
```

prints

```text
Shelf 1.0: 2 books
```

Then press **Check**. (Did you add a book of your own to `App`? Then your number is a different one, and that is fine.)

The usual slip: `App` or `App.java` in `<mainClass>`. With `App`, `java -jar` says
`Error: Could not find or load main class App`. Java needs the full name, package and all, with no `.java`.
:::

:::step{type=try title="Your first library: a few lines in pom.xml" file="16-packages-and-maven/pom.xml" line="15-17"}
Java brings a lot with it, but not everything. For the rest there are **libraries**: classes that other people wrote,
packed into jars. **Maven Central** is their public store, with hundreds of thousands of libraries, in millions of
versions. And here is Maven's superpower: you write down which library you want, and Maven fetches it, together with
everything that this library needs itself.

In the next chapter Shelf needs **JUnit**, the library for tests. Put it into the project now. Open `pom.xml`, and add
these lines between `</properties>` and `<build>`:

```xml
  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>6.1.3</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
```

| Line | It answers | Here |
|---|---|---|
| `groupId` | Who makes it? | the JUnit team, `org.junit.jupiter` |
| `artifactId` | What is it called? | `junit-jupiter` |
| `version` | Which one exactly? | `6.1.3` |
| `scope` | Who may use it? | `test`: only the tests |

The first three are the library's address in the store. Your own project has one too: look at lines 8 to 10 of this file,
`com.labbox`, `shelf` and `1.0`. A library that the whole program uses gets no `scope` line. For a second library you add
a second `<dependency>` inside the same `<dependencies>`.

Now ask Maven what Shelf depends on:

```bash run
cd /workspace/16-packages-and-maven && mvn -o dependency:tree
```

In the middle of its answer stands this:

```text
[INFO] com.labbox:shelf:jar:1.0
[INFO] \- org.junit.jupiter:junit-jupiter:jar:6.1.3:test
[INFO]    +- org.junit.jupiter:junit-jupiter-api:jar:6.1.3:test
[INFO]    |  +- org.opentest4j:opentest4j:jar:1.3.0:test
[INFO]    |  +- org.junit.platform:junit-platform-commons:jar:6.1.3:test
[INFO]    |  +- org.apiguardian:apiguardian-api:jar:1.1.2:test
[INFO]    |  \- org.jspecify:jspecify:jar:1.0.0:test
[INFO]    +- org.junit.jupiter:junit-jupiter-params:jar:6.1.3:test
[INFO]    \- org.junit.jupiter:junit-jupiter-engine:jar:6.1.3:test
[INFO]       \- org.junit.platform:junit-platform-engine:jar:6.1.3:test
```

You asked for one library, and eight more came along, because JUnit needs them. By hand, you would have to find each of
them, in the right version. (The `test` at the end of every line is the scope.)

- Is only the first line there? Then the block is not in the file yet, or the file is not saved.
- `Unrecognised tag: 'dependency'` means that the outer pair, `<dependencies>` and `</dependencies>`, is missing.
- Where do you get these lines for another library? Look it up on `central.sonatype.com`: its page has them, ready to
  copy. This lab's machine has no internet, so here you find only the libraries of this course. On your own computer you
  leave out `-o`, and Maven fetches the rest.
:::

:::step{type=try title="Java on your own computer"}
Everything so far ran on the lab's machine. For your own projects at home you need three things: a **JDK**, the Java tools
from chapter 1, then **Maven**, and an **editor**. The commands in this table are for **your own computer**, not for this
lab. They fetch programs from the internet:

| Your computer | Java 25 | Maven |
|---|---|---|
| Windows 10 or 11 | `winget install EclipseAdoptium.Temurin.25.JDK` | a zip file: see `maven.apache.org/install.html` |
| macOS, with Homebrew | `brew install --cask temurin@25` | `brew install maven` |
| Ubuntu 22.04 or newer | `sudo apt update`, then `sudo apt install openjdk-25-jdk` | `sudo apt install maven` |

Would you rather click than type? `adoptium.net` has installers for Windows and macOS. **Temurin** is a free build of Java,
the same one that this lab uses. Java 27 is out already, but 25 is the newest version with **long-term support**: it gets
repairs for years.

Then open a **new** terminal window, so that it knows the new programs, and ask both for their version. Try it here first,
to see what the answer looks like:

```bash run
java -version && mvn -version
```

```text
openjdk version "25.0.5.1" 2026-11-17 LTS
OpenJDK Runtime Environment Temurin-25.0.5.1+2 (build 25.0.5.1+2-LTS)
OpenJDK 64-Bit Server VM Temurin-25.0.5.1+2 (build 25.0.5.1+2-LTS, mixed mode, sharing)
Apache Maven 3.10.3 (4234abdc589185140e07bdddc1df8641e20288df)
```

(A few more lines about your computer follow. At home, the numbers after 25 may be different.)

For the editor, two good ones are free:

- **VS Code**, from `code.visualstudio.com`. Open its Extensions view, search for `java`, and install the **Extension Pack
  for Java**. Then a small **Run** stands above every `main`.
- **IntelliJ IDEA**, from `jetbrains.com/idea`. It is made for Java, and all its core tools for Java are free.

Now make a folder, open it in the editor, make a file `Hello.java`, and write the program of chapter 1 once more. In the
editor's terminal, `java Hello.java` works exactly as it did here. For a Maven project, open the folder that holds
`pom.xml`. Your files of this course stay here in the lab, so copy the text of the ones that you want to take with you.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
A class starts with `package shelf.loans;` and is called `Renewal`. Where does its file belong, under `src/main/java`?
:::
- [ ] `shelf.loans/Renewal.java`
- [ ] `shelf/loans/renewal/Renewal.java`
- [x] `shelf/loans/Renewal.java`
:::explain
One folder for each part of the package: `shelf`, and inside it `loans`. The class itself gets no folder of its own.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `mvn -o -q package` mean?
:::
- [x] Build the jar offline, and show only problems
- [ ] Build the jar, and start it without showing its output
- [ ] Fetch new versions of the libraries, then build the jar
:::explain
`package` compiles, tests and makes the jar. `-o` stays offline, so nothing is fetched, and `-q` keeps Maven quiet unless
something is wrong. It never starts your program.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Which folder can you delete without losing any work?
:::
- [ ] `src/main/java`
- [x] `target`
- [ ] the folder holding `pom.xml`
:::explain
`target` only holds what Maven made from your files. `mvn package` makes it again.
:::
:::

:::step{type=deep-dive title="Go deeper: access between packages, Gradle and the class path"}
**Package-private.** A class, method or field with no `public` or `private` is visible only inside its own
package. That is the quiet default, and a good one: make public only what other packages need.

**Gradle.** The other big Java build tool, used by most Android apps. It describes the build in code instead of XML, but
the folders and the ideas are the same.

**The class path.** `-cp` (chapter 10) is a list of folders and jars where Java looks for classes. Maven builds the
class path for you from the dependencies in `pom.xml`, which is why real projects rarely type `-cp` by hand.

**Fat jars.** `shelf.jar` holds only Shelf's own classes. A Spring Boot jar also packs every library inside, so one
file runs the whole application anywhere Java is installed.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Give a class a package and put its file in the matching folders, and import it from another package.
- Build a project with `mvn -o -q package`, using Maven's standard layout and `pom.xml`.
- Look inside a jar with `jar tf`, and run classes by their full name.
- Make a jar runnable with `java -jar` by naming its main class.
- Add a library to `pom.xml` with its `groupId`, `artifactId`, `version` and `scope`, and see what comes along with it.
- Put Java, Maven and an editor on your own computer.

:::photo{src="/lesson-images/java/java-16-sketch.webp" alt="Sketchnote: Packages and Maven. A package is a class's address; the folders must spell it, shelf.catalog lives in shelf/catalog. Flow: package shelf.catalog;, src/main/java/shelf/catalog, mvn -o -q package, target/shelf.jar, java -jar target/shelf.jar. Remember: import uses the full name, shelf.catalog.Catalog; pom.xml describes the project to Maven; target can be deleted, Maven makes it again; mainClass needs the full name, shelf.App." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 18: tests with JUnit, so Shelf can prove it works, every time anything changes.
:::
