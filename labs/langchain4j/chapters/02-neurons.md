:::step{type=story title="Will the 7:15 be late?"}
Every evening the station master at Pune decides whether to warn tomorrow morning's passengers that the 7:15 Ghat
Express will be late. She knows the signs from experience: heavy rain makes it slower, a holiday rush makes it
slower, track work on the ghat makes it much slower. She weighs them in her head and decides.

Chapter 1 learned one number from data, a threshold. Real decisions depend on several things at once, some more than
others. The building block that weighs several inputs and decides is an **artificial neuron**, and stacks of them are
what "deep learning" means. A large language model is, underneath, billions of these simple calculations.

:::mission
Build one neuron in Java, then train it on past mornings until it predicts, like the station master, which trains
will be late.
:::
:::

:::step{type=concept title="A neuron: weigh, add, decide"}
An artificial neuron is a very small function:

1. it takes some **inputs** (numbers), for example rain = 1, holiday = 0, track work = 1;
2. it multiplies each input by a **weight**, which says how much that input matters;
3. it adds them up, plus one more number, the **bias**, which shifts how easily it fires;
4. it **fires** (answers 1) if the total is above zero, and stays quiet (answers 0) otherwise.

```text
total = rain × w1 + holiday × w2 + trackWork × w3 + bias
late  = total > 0 ? 1 : 0
```

:::diagram{name="l4j-neuron"}
The neuron this chapter trains, on one morning: holiday and track work, no rain.
:::

The inputs come from the world. The **weights and the bias are what the neuron learns**: they are its knowledge. Those
adjustable numbers have a general name you will meet everywhere: **parameters**. When people say a language model
"has 8 billion parameters", they mean 8 billion numbers like `w1`, learned in training.

The name comes from biology: a brain cell receives signals from others, and fires when the combined signal is strong
enough. The artificial version borrows only that idea; it is plain arithmetic.

**Check yourself:** with weights 0.5, 0.5 and a bias of -0.4, does the neuron fire for inputs 1 and 0? (0.5 + 0 - 0.4
= 0.1, above zero: yes, it fires.)
:::

:::step{type=history title="From a lab in Buffalo to billions of parameters"}
In **1943** Warren McCulloch and Walter Pitts described a mathematical model of a brain cell that adds its inputs and
fires past a threshold. In **1958** the psychologist **Frank Rosenblatt**, at the Cornell Aeronautical Laboratory in
Buffalo, New York, added the missing piece: a rule for **learning** the weights from examples. He called his neuron
the **perceptron**, and built it in hardware: the **Mark I Perceptron**, with a camera of 400 light sensors wired to
motors that turned knobs (the weights), learned to tell simple shapes apart.

:::photo{src="/lesson-images/langchain4j/mark-i-perceptron.webp" alt="The Mark I Perceptron in 1960: a camera on a tripod in front of tall cabinets of wiring, labelled S-unit monitor, association units and response panel" credit="John C. Hay and Albert E. Murray" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AMark_I_Perceptron%2C_Figure_2_of_operator%27s_manual.png"}
The Mark I Perceptron, from its 1960 operator's manual: the camera was its eye.
:::

:::before{title="One neuron is not enough"}
In **1969** Marvin Minsky and Seymour Papert published a book, *Perceptrons*, proving that a single neuron cannot learn
some very simple rules, for example "late if it rains **or** there is track work, **but not both**" (that rule is
called XOR). Funding for neural networks dried up for more than a decade.
:::

The answer was **layers**: neurons whose outputs feed other neurons can learn rules that one neuron cannot. In **1986**
David Rumelhart, Geoffrey Hinton and Ronald Williams showed how to train such networks with **backpropagation**, which
works out how much each weight in every layer contributed to a mistake. Networks with many layers became **deep
learning**. They needed two more things to shine, lots of data and fast hardware, and both arrived in the 2010s:
graphics cards, built for games, turned out to be ideal for multiplying millions of weights at once.

:::solved
**Learning, not programming.** A neural network is a long chain of the calculation you will write today. Its behaviour
is not written by anyone; it is in its weights, found by training. GPT-3 (2020) had 175 billion of them.
:::

:::timeline
- **1943** McCulloch and Pitts: a mathematical neuron.
- **1958** Rosenblatt's perceptron learns its own weights.
- **1969** *Perceptrons*: one neuron cannot learn XOR.
- **1986** Backpropagation trains networks with many layers.
- **2012** Deep networks on graphics cards win at recognising images.
- **2020** GPT-3: 175 billion parameters.
:::

:::funfact
In 1958 *The New York Times* reported that the Navy expected the perceptron to "be able to walk, talk, see, write,
reproduce itself and be conscious of its existence". What the reporters had been shown was a computer that learned, in 50
tries, to tell cards marked on the left from cards marked on the right.
:::
:::

:::step{type=example title="Worked example: weighing inputs" file="02-neurons/src/main/java/com/setu/Neuron.java" line="13-17"}
Here is the same weigh-and-add idea for a different decision, whether to open a second ticket window (only to read;
it is not in your project):

```java
// inputs: queue length in tens of people, minutes to the next train (in tens)
static boolean openSecondWindow(double queue, double minutes) {
    double total = queue * 0.8 + minutes * -0.3 - 1.0;  // weights 0.8, -0.3; bias -1.0
    return total > 0;
}
```

With 30 people in the queue (3.0) and 10 minutes to the train (1.0): 2.4 - 0.3 - 1.0 = 1.1, above zero, so open the
window. Notice the negative weight: the more time before the train, the less urgent. Weights can push either way.

That method knows it has two inputs. Yours will not: a neuron can have two inputs or two thousand, so they come in an
array. This is how Java adds up products from two arrays of the same length, here the price of a snack order:

```java
static double orderTotal(int[] pieces, double[] prices, double packingFee) {
    double sum = packingFee;                    // the fee counts once, whatever is in the order
    for (int i = 0; i < pieces.length; i++) {
        sum += pieces[i] * prices[i];           // piece count i belongs to price i
    }
    return sum;
}
```
:::

:::step{type=task task=neuron_fire title="Your turn: make the neuron fire" file="02-neurons/src/main/java/com/setu/Neuron.java" line="13-17"}
Finish `Neuron.fire(inputs, weights, bias)`. `inputs` can have any length, and `weights` has one weight for each input.

- Weigh and add: every input counts as much as its own weight says, and the bias counts once.
- Return `1` when the total is **greater than** zero, otherwise `0`. A total of exactly zero does not fire.

Try these by hand before you write code. Check uses cases like them:

| inputs | weights | bias | total | `fire` returns |
|---|---|---|---|---|
| [1, 0] | [0.5, 0.5] | -0.4 | 0.1 | 1 |
| [1, 1] | [0.5, -0.5] | 0 | 0 | 0 |
| [0, 0] | [0.9, 0.9] | -0.1 | -0.1 | 0 |

The usual slips:

- `total >= 0`. Then a neuron with all weights at 0 fires for everything, and training starts from the wrong guess (see
  the trace in the next step: the first guess must be 0).
- Adding the bias inside the loop. Then it counts once for every input.

Press **Check**.
:::

:::step{type=concept title="Training: nudge the weights towards the right answer"}
A neuron with the wrong weights makes wrong predictions. Rosenblatt's **perceptron rule** fixes them a little at a time,
using examples where you know the answer:

1. start with every weight, and the bias, at 0;
2. for one example, compute the neuron's guess with `fire`;
3. the **error** is `answer - guess`: 0 if it was right, +1 if it said "on time" for a late train, -1 the other way;
4. move each weight by `rate × error × input`, and the bias by `rate × error`;
5. do this for every example, and repeat the whole pass (an **epoch**) several times.

Read step 4 slowly, because it is the heart of all machine learning. When the guess is right, the error is 0 and
nothing changes. When the neuron wrongly said "on time" on a rainy morning, the rain weight grows, so next time rain
pushes the total up. An input that was 0 changes nothing, because it did not cause the mistake. The **learning rate**
(`rate`, here 0.1) is the size of each nudge: too big and the weights jump around, too small and training is slow.

:::trace{title='Training on one example: rain, no holiday, track work; the train was late'}
| step | weights | bias | total | guess | error | note |
|---|---|---|---|---|---|---|
| start | [0, 0, 0] | 0 | 0 | 0 | 1 | All zero: the total is 0, so it does not fire, but the train was late. |
| update | [0.1, 0, 0.1] | 0.1 | | | | Rain and track work were 1, so their weights grow by 0.1 × 1 × 1. Holiday was 0: unchanged. |
| again | [0.1, 0, 0.1] | 0.1 | 0.3 | 1 | 0 | Same example: 0.1 + 0.1 + 0.1 = 0.3, it fires. Right, so nothing changes. |
:::

Large language models are trained with a more powerful relative of this rule (backpropagation with gradient descent),
over trillions of words, on thousands of graphics cards for months. But every step is still: guess, measure the
error, nudge every weight a little in the direction that would have been less wrong.
:::

:::step{type=task task=train_neuron title="Your turn: train the neuron" file="02-neurons/src/main/java/com/setu/Neuron.java" line="19-24"}
Finish `Neuron.train(xs, ys, epochs, rate)`: turn the five steps above into code.

- `xs[k]` holds the inputs of example `k`, and `ys[k]` its right answer (0 or 1). All examples have the same number of
  inputs.
- Start with every weight and the bias at zero, and let `fire` make each guess.
- After **every** example, nudge every weight and the bias. Do not wait for the end of the epoch: the next guess must
  already use the new weights.
- Go through all the examples `epochs` times, each time from the first of `xs` to the last. Then return `new Weights(...)`
  with what you learned.
- `epochs` and `rate` belong to the caller. Use the two parameters, not the numbers of this page.

Work through the trace above with your own code in mind: after its one example, your weights must be [0.1, 0, 0.1] and
your bias 0.1. When you run the program, it prints the weights it found from eight mornings and its prediction for each.

The usual slip: forgetting the bias. The weights alone cannot say "on time unless the inputs add up to enough", and some
mornings stay wrong however many epochs you run.

```bash run
cd /workspace/02-neurons && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="The neuron learned the station master's rule"}
```text
$ mvn -q compile exec:java
weights [0.1, 0.2, 0.30000000000000004], bias -0.2
[0.0, 0.0, 0.0] -> predicted 0, actual 0
[1.0, 0.0, 0.0] -> predicted 0, actual 0
[0.0, 1.0, 0.0] -> predicted 0, actual 0
[0.0, 0.0, 1.0] -> predicted 1, actual 1
[1.0, 1.0, 0.0] -> predicted 1, actual 1
[1.0, 0.0, 1.0] -> predicted 1, actual 1
[0.0, 1.0, 1.0] -> predicted 1, actual 1
[1.0, 1.0, 1.0] -> predicted 1, actual 1
```

Look at the weights it found: track work (0.3) matters most, then the holiday (0.2), then rain (0.1), and the bias
(-0.2) means "on time unless the inputs add up to more than 0.2". From eight past mornings the neuron worked out that
track work alone makes the train late, while rain or a holiday alone does not, but any two together do. Nobody wrote
that rule.

The `0.30000000000000004` is not a bug in your code: computers store decimals in binary, and 0.1 added three times is
not exactly 0.3. Models live with tiny rounding everywhere; it does not change the decisions.
:::

:::step{type=try title="What one neuron cannot learn, and two layers can" file="02-neurons/src/main/java/com/setu/Xor.java" line="29-34"}
Here is Minsky and Papert's problem: the train is late if it rains **or** there is track work, **but not both**. Programmers call
this rule XOR ("exclusive or"). There are only four cases, so you can draw them all:

```text
track work
    1 |   late         on time
      |
    0 |   on time      late
      +-------------------------
          0            1         rain
```

One neuron can only draw a single straight line through this picture: on one side it fires, on the other it does not. Look for
a straight line with both "late" on one side and both "on time" on the other. There is none.

`Xor.java` gives the four cases to **your** `train`, and then tries something else with **your** `fire`:

```bash run
cd /workspace/02-neurons && mvn -q compile exec:java -Dexec.mainClass=com.setu.Xor
```

```text
One neuron:
  after 10 epochs: weights [0.0, -0.1], bias 0.1
  after 1000 epochs: weights [0.0, -0.1], bias 0.1
  [0.0, 0.0] -> predicted 1, actual 0   wrong
  [1.0, 0.0] -> predicted 1, actual 1
  [0.0, 1.0] -> predicted 0, actual 1   wrong
  [1.0, 1.0] -> predicted 0, actual 0
Two layers:
  [0.0, 0.0] -> predicted 0, actual 0
  [1.0, 0.0] -> predicted 1, actual 1
  [0.0, 1.0] -> predicted 1, actual 1
  [1.0, 1.0] -> predicted 0, actual 0
```

**One neuron fails.** After a thousand epochs it still gets two of the four cases wrong, and training longer never fixes it: the
weights after 10 epochs are exactly the weights after 1,000. Each pass ends where it began.

**Two layers get all four right.** The method `twoLayers` calls `fire` three times. Two neurons read the rain and the track work.
The third reads only what those two said:

| rain, track work | `any` says | `both` says | the third neuron adds up | it says |
|---|---|---|---|---|
| 0, 0 | 0 | 0 | 0 - 0 - 0.5 = -0.5 | 0, on time |
| 1, 0 | 1 | 0 | 1 - 0 - 0.5 = 0.5 | 1, late |
| 0, 1 | 1 | 0 | 1 - 0 - 0.5 = 0.5 | 1, late |
| 1, 1 | 1 | 1 | 1 - 2 - 0.5 = -1.5 | 0, on time |

The first layer turned the two inputs into two better ones, "at least one of them" and "both of them". With those, one straight
line is enough. Every layer of a big network does this: it rewrites its input into something the next layer can use. That
is why networks are built in layers, and why the deep in deep learning means "many layers".

We chose the nine numbers of `twoLayers` by hand. Your `train` could not find them, because it only knows the error of the last
neuron. Backpropagation works out the error of every neuron in every layer, and so it can.
:::

:::step{type=predict title="Guess first"}
:::question
A trained neuron has weights rain 0.1, holiday 0.2, track work 0.3 and bias -0.2. Tomorrow has a holiday rush and
track work, but no rain. What does it predict?
:::
- [x] Late: 0.2 + 0.3 - 0.2 = 0.3, above zero
- [ ] On time: 0.1 - 0.2 = -0.1, below zero
- [ ] Nothing yet: it must be trained on this day first
:::explain
Once trained, a neuron just computes: weigh, add, compare. Training is slow; using the trained weights (called
**inference**) is fast. The same is true of a language model answering your question.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does a model "learn" during training?
:::
- [ ] New lines of code for its `fire` method
- [ ] A list of all examples, to look them up later
- [x] Numbers: its weights and its biases
:::explain
The code (`fire`) never changes; training only changes the numbers it uses. A language model's knowledge, all of it,
is stored in its parameters.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why are neural networks built from many layers?
:::
- [ ] Each layer can then learn a different language
- [x] Together they learn rules that one neuron cannot
- [ ] Each layer checks the answer of the one before it
:::explain
A single neuron can only separate cases with a straight line. Layers combine such simple decisions into complex ones. A
language model has dozens of layers, each turning the text into a richer representation for the next.
:::
:::

:::step{type=deep-dive title="Go deeper: from one neuron to a transformer"}
**No jump.** "Fire if above zero" jumps from 0 to 1. Real networks use functions without a jump (sigmoid, ReLU, GELU), so
a small change in a weight makes a small change in the output. That is what lets backpropagation work out how to nudge
millions of weights at once.

**Layers as matrices.** A layer of 1,000 neurons, each with 1,000 inputs, is one multiplication of a vector by a
1,000 by 1,000 matrix: a million small steps, each one a multiplication and an addition. A graphics card built for data centres,
such as NVIDIA's H100, does hundreds of trillions of these small steps a second, which is why AI runs on such cards.

**What a parameter costs.** A model with 8 billion parameters, stored as 16-bit numbers, needs about 16 GB of memory
just to hold its weights, before it reads a single word. That is why the biggest models run in data centres, and why
"small" open models (chapter 24) are popular for laptops.
:::

:::step{type=recap}
You can now:

- explain an artificial neuron: inputs times weights, plus a bias, fire above zero;
- write `fire` and train it with Rosenblatt's perceptron rule;
- explain parameters, training, epochs, the learning rate and inference;
- say why one neuron cannot learn XOR, and solve it with two layers.

Next, chapter 3: from numbers to words. How computers learned to handle language, ending with a tiny language model
that predicts the next word.

:::photo{src="/lesson-images/langchain4j/l4j-02-notes.webp" alt="Sketchnote, One neuron (weigh, add, decide, learn): A neuron multiplies each input by a weight, adds them and a bias, and fires if the total is above zero. Training nudges the weights. The flow: Inputs, Times weights, Add the bias, Above zero? Fire. What we found: learned weights: rain 0.1, holiday 0.2, track work 0.3; track work alone, or any two signs: late; XOR stayed 2 of 4 wrong after 1,000 epochs; weights and biases are the parameters." ai="true"}
One page of notes for this chapter.
:::
:::
