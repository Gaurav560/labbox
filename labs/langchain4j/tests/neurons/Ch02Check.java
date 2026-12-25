package com.setu.check;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.function.ToIntFunction;

import org.junit.jupiter.api.Test;

import com.setu.Neuron;

class Ch02Check {

    /** One call of fire, with every number that it needs. */
    record Call(double[] in, double[] w, double bias) {
        double weighed(int from, int to) {
            double sum = 0;
            for (int i = from; i < to; i++) sum += in[i] * w[i];
            return sum;
        }

        double weighed() { return weighed(0, in.length); }

        int right() { return weighed() + bias > 0 ? 1 : 0; }

        /** "1.0 × 0.5 + 0.0 × 0.5, plus the bias -0.4, is 0.1" */
        String sum() {
            StringBuilder b = new StringBuilder();
            for (int i = 0; i < in.length; i++) b.append(i == 0 ? "" : " + ").append(in[i]).append(" × ").append(w[i]);
            return b + ", plus the bias " + bias + ", is " + number(weighed() + bias);
        }

        @Override
        public String toString() { return "fire(" + Arrays.toString(in) + ", " + Arrays.toString(w) + ", " + bias + ")"; }
    }

    static String number(double d) {
        String s = String.format(Locale.ROOT, "%.2f", d);
        return s.endsWith("0") ? s.substring(0, s.length() - 1) : s;
    }

    /** No total is so near to zero that the order of adding could decide, except the last one, which is exactly zero. */
    static final List<Call> CALLS = List.of(
            new Call(new double[] {1, 0}, new double[] {0.5, 0.5}, -0.4),
            new Call(new double[] {0, 0}, new double[] {0.9, 0.9}, -0.1),
            new Call(new double[] {1, 1}, new double[] {0.3, 0.3}, -0.7),    // without the bias it would fire
            new Call(new double[] {0, 0}, new double[] {0.9, 0.9}, 0.2),     // the bias alone makes it fire
            new Call(new double[] {1, 1, 1}, new double[] {0.2, 0.3, 0.4}, -0.8),
            new Call(new double[] {2, 0}, new double[] {-1, 5}, 1.0),
            new Call(new double[] {3, 1}, new double[] {0.5, -2}, 0.25),     // above zero on the way, below it at the end
            new Call(new double[] {1}, new double[] {0.6}, -0.5),
            new Call(new double[] {0, 0, 0, 2}, new double[] {1, 1, 1, 0.5}, -0.5),
            new Call(new double[] {1, 1}, new double[] {0.5, -0.5}, 0.0));

    /** What the usual slips would answer, and what to say to each. */
    static final Map<ToIntFunction<Call>, String> FIRE_SLIPS = new LinkedHashMap<>();
    static {
        FIRE_SLIPS.put(c -> 0, "Your method always answers 0.");
        FIRE_SLIPS.put(c -> c.weighed() > 0 ? 1 : 0, "The bias does not count in your total. Add it, once.");
        FIRE_SLIPS.put(c -> c.weighed() + c.in().length * c.bias() > 0 ? 1 : 0, "Your bias counts once for every input. It must count once: add it outside the loop.");
        FIRE_SLIPS.put(c -> c.weighed() - c.bias() > 0 ? 1 : 0, "The bias is part of the total: add it to the weighed inputs, then compare the total with 0. Yours is taken away, or the sum is compared with it.");
        FIRE_SLIPS.put(c -> c.weighed(0, c.in().length - 1) + c.bias() > 0 ? 1 : 0, "The last input does not count in your total. The loop must reach every index below inputs.length.");
        FIRE_SLIPS.put(c -> c.weighed(1, c.in().length) + c.bias() > 0 ? 1 : 0, "The first input does not count in your total. Indexes start at 0.");
        FIRE_SLIPS.put(c -> Arrays.stream(c.in()).sum() + c.bias() > 0 ? 1 : 0, "Your total adds up the inputs, but not how much each one matters: multiply every input by its own weight.");
        FIRE_SLIPS.put(c -> Arrays.stream(c.w()).sum() + c.bias() > 0 ? 1 : 0, "Your total adds up the weights, whatever the inputs are: multiply every weight by its own input.");
        FIRE_SLIPS.put(c -> Arrays.stream(c.in()).sum() + Arrays.stream(c.w()).sum() + c.bias() > 0 ? 1 : 0, "Multiply each input by its weight; you add the two.");
        FIRE_SLIPS.put(c -> c.weighed(c.in().length - 1, c.in().length) > 0 ? 1 : 0, "Only the last input counts: each step of the loop throws away the total so far. Add to the total with +=.");
        FIRE_SLIPS.put(c -> {
            double total = c.bias();
            for (int i = 0; i < c.in().length; i++) if ((total += c.in()[i] * c.w()[i]) > 0) return 1;
            return 0;
        }, "Your neuron decides before it has added up every input. Compare the total with 0 after the loop, not inside it.");
        FIRE_SLIPS.put(c -> {
            int total = 0;
            for (int i = 0; i < c.in().length; i++) total += c.in()[i] * c.w()[i];
            return total + c.bias() > 0 ? 1 : 0;
        }, "Your total is an int, so everything after the point is cut off at every step. Make it a double.");
        FIRE_SLIPS.put(c -> 1 - c.right(), "0 and 1 are the wrong way round: 1 when the total is greater than 0.");
        FIRE_SLIPS.put(c -> c.right() == 1 ? 1 : -1, "A neuron that stays quiet answers 0, not -1.");
    }

    @Test
    void neuronFire() {
        R.task("neuron_fire", () -> {
            int[] got = new int[CALLS.size()];
            StringBuilder screen = new StringBuilder();
            for (int i = 0; i < got.length; i++) {
                int k = i;
                screen.append(R.printed(() -> got[k] = Neuron.fire(CALLS.get(k).in().clone(), CALLS.get(k).w().clone(), CALLS.get(k).bias())));
            }
            for (int i = 0; i < got.length; i++) {
                Call c = CALLS.get(i);
                if (got[i] == c.right()) continue;
                String hint = null;
                for (Map.Entry<ToIntFunction<Call>, String> slip : FIRE_SLIPS.entrySet()) {
                    if (hint == null && CALLS.stream().mapToInt(slip.getKey()).boxed().toList().equals(Arrays.stream(got).boxed().toList())) hint = slip.getValue();
                }
                if (Arrays.stream(got).allMatch(g -> g == 0) && screen.toString().contains("1")) hint = "Your method prints its answer. Return it: whoever calls fire gets only what comes after return.";
                if (hint == null && c.weighed() + c.bias() == 0) hint = "Here the total is exactly 0: the neuron fires only when it is greater than 0.";
                R.fail("neuron_fire", c + " is wrong: " + c.sum() + (c.right() == 1 ? ", above 0, so it fires." : ", not above 0, so it stays quiet.")
                        + (hint == null ? "" : " " + hint), String.valueOf(c.right()), String.valueOf(got[i]));
                return;
            }
            R.pass("neuron_fire", "A weighted sum and a threshold: every neural network is built from this one calculation.");
        });
    }

    /** train makes its guesses with fire: while fire is wrong, a failed training says nothing about train. */
    static boolean fireIsRight() {
        return CALLS.stream().allMatch(c -> Neuron.fire(c.in().clone(), c.w().clone(), c.bias()) == c.right());
    }

    static final double[][] TWO = {{0, 0}, {0, 1}, {1, 0}, {1, 1}};
    static final double[][] DAYS = {{0, 0, 0}, {1, 0, 0}, {0, 1, 0}, {0, 0, 1}, {1, 1, 0}, {1, 0, 1}, {0, 1, 1}, {1, 1, 1}};
    static final int[] AND = {0, 0, 0, 1}, OR = {0, 1, 1, 1}, XOR = {0, 1, 1, 0}, LATE = {0, 0, 0, 1, 1, 1, 1, 1};

    static int guess(double[] x, double[] w, double bias) { return new Call(x, w, bias).right(); }

    /** What the usual slips are called here, and what to say to each. */
    static final Map<String, String> TRAIN_SLIPS = new LinkedHashMap<>();
    static {
        TRAIN_SLIPS.put("nothing learned", "Nothing was learned: every weight and the bias are still 0.");
        TRAIN_SLIPS.put("no bias", "Your bias stays 0. It learns too: after every example it moves by rate × error.");
        TRAIN_SLIPS.put("bias lost", "Your weights are right, but the bias that you learned is not in the Weights that you return.");
        TRAIN_SLIPS.put("blind", "Your bias learns, but the guesses are made without it. Give fire the bias that you have so far.");
        TRAIN_SLIPS.put("batch", "Your weights change only at the end of the epoch, with all nudges together. Change them after every example, so that the next guess already uses them.");
        TRAIN_SLIPS.put("once", "These are the weights after one single epoch. The outer loop must run `epochs` times, and the weights and the bias must keep what they learned: set them to 0 once, before the first epoch.");
        TRAIN_SLIPS.put("one less", "These are the weights after one epoch too few. Count again how often your outer loop runs: exactly `epochs` times.");
        TRAIN_SLIPS.put("one more", "These are the weights after one epoch too many. Count again how often your outer loop runs: exactly `epochs` times.");
        TRAIN_SLIPS.put("always 20", "Your outer loop always runs 20 times. How often is for the caller to say: use the parameter `epochs`.");
        TRAIN_SLIPS.put("rate 0.1", "Your nudges always have the size 0.1. How big they are is for the caller to say: use the parameter `rate`.");
        TRAIN_SLIPS.put("no rate", "Your nudges have the size 1: the rate is missing. Multiply by the parameter `rate`.");
        TRAIN_SLIPS.put("no guess", "Your weights move after every example, also after a right guess. The error is the right answer minus the guess, so it is 0 when the neuron was right.");
        TRAIN_SLIPS.put("reversed", "Your weights move the wrong way. The error is the right answer minus the guess: +1 when the neuron stayed quiet and should have fired.");
        TRAIN_SLIPS.put("only plus", "After a mistake your weights only grow. When the neuron fired and should have stayed quiet, the error is -1, and the nudges go down.");
        TRAIN_SLIPS.put("no input", "After a mistake all your weights move, also those whose input was 0. Multiply the nudge of each weight by its own input.");
        TRAIN_SLIPS.put("bias for every input", "Your bias is nudged once for every input. Nudge it once for every example, outside the loop over the weights.");
        TRAIN_SLIPS.put("again", "Your guess is made again while the weights are changing. Make one guess for each example, keep its error in a variable, and use that error for every weight and the bias.");
        TRAIN_SLIPS.put("weights 1", "Your weights do not start at 0.");
        TRAIN_SLIPS.put("bias 1", "Your bias does not start at 0.");
        TRAIN_SLIPS.put("no last", "The last example is never used. The loop must reach every index below xs.length.");
        TRAIN_SLIPS.put("no first", "The first example is never used. Indexes start at 0.");
        TRAIN_SLIPS.put("backwards", "You go through the examples from the last to the first. Start with the first of `xs`.");
        TRAIN_SLIPS.put("first weight", "Only the first weight learns. Nudge every weight, each with its own input.");
        TRAIN_SLIPS.put("swapped", "Your two loops are the wrong way round: one example is repeated until it is learned, then the next one, and the first is forgotten. The outer loop counts the epochs, the inner one goes through all the examples.");
    }

    /** The five steps of the lesson, with one of the slips above built in ("" for none). */
    static Neuron.Weights trained(String slip, double[][] xs, int[] ys, int epochs, double rate) {
        int n = xs.length;
        int rounds = switch (slip) { case "nothing learned" -> 0; case "once" -> 1; case "one less" -> epochs - 1; case "one more" -> epochs + 1; case "always 20" -> 20; default -> epochs; };
        double step = switch (slip) { case "rate 0.1" -> 0.1; case "no rate" -> 1; default -> rate; };
        List<Integer> order = new ArrayList<>();
        for (int i = 0; i < rounds * n; i++) order.add(slip.equals("swapped") ? i / rounds : slip.equals("backwards") ? n - 1 - i % n : i % n);
        double[] w = new double[xs[0].length], old = w;
        if (slip.equals("weights 1")) Arrays.fill(w, 1);
        double bias = slip.equals("bias 1") ? 1 : 0, oldBias = bias;
        for (int i = 0; i < order.size(); i++) {
            int k = order.get(i);
            if (i % n == 0) {   // a new epoch
                old = w.clone();
                oldBias = bias;
            }
            if (slip.equals("no last") && k == n - 1 || slip.equals("no first") && k == 0) continue;
            double[] x = xs[k];
            int error = ys[k] - (slip.equals("batch") ? guess(x, old, oldBias) : guess(x, w, slip.equals("blind") ? 0 : bias));
            if (slip.equals("no guess")) error = ys[k];
            if (slip.equals("reversed")) error = -error;
            if (slip.equals("only plus")) error = Math.abs(error);
            for (int j = 0; j < (slip.equals("first weight") ? 1 : w.length); j++) {
                if (slip.equals("again")) error = ys[k] - guess(x, w, bias);
                w[j] += step * error * (slip.equals("no input") ? 1 : x[j]);
            }
            if (slip.equals("again")) error = ys[k] - guess(x, w, bias);
            if (!slip.equals("no bias")) bias += step * error * (slip.equals("bias for every input") ? w.length : 1);
        }
        return new Neuron.Weights(w, slip.equals("bias lost") ? 0 : bias);
    }

    static boolean same(Neuron.Weights a, Neuron.Weights b) {
        if (a == null || a.w() == null || a.w().length != b.w().length || Math.abs(a.bias() - b.bias()) > 1e-6) return false;
        for (int i = 0; i < a.w().length; i++) if (Math.abs(a.w()[i] - b.w()[i]) > 1e-6) return false;
        return true;
    }

    /** A small training whose numbers are exact in binary: every right train ends with the same weights, and each usual slip with other ones. */
    record Small(String name, double[][] xs, int[] ys, int epochs, double rate) {
        Neuron.Weights learners() { return Neuron.train(xs, ys, epochs, rate); }
        Neuron.Weights with(String slip) { return trained(slip, xs, ys, epochs, rate); }
    }

    /** The first one is small enough for pencil and paper. XOR is never learned, so every epoch changes something. */
    static final List<Small> SMALL = List.of(
            new Small("OR (the examples [0, 0], [0, 1], [1, 0], [1, 1], in this order)", TWO, OR, 1, 0.5),
            new Small("the four examples of XOR ([0, 0], [0, 1], [1, 0], [1, 1], in this order)", TWO, XOR, 3, 0.25),
            new Small("AND", TWO, AND, 20, 0.5), new Small("the late-train days", DAYS, LATE, 2, 0.25),
            new Small("two examples, [2] and [1]", new double[][] {{2}, {1}}, new int[] {1, 0}, 3, 0.5));

    /** What went wrong, when the learner's weights are those of one usual slip in all of these trainings; or null. */
    static String slip() {
        List<Neuron.Weights> got = new ArrayList<>();
        for (Small s : SMALL) got.add(s.learners());
        for (Map.Entry<String, String> e : TRAIN_SLIPS.entrySet()) {
            boolean fits = true;
            for (int i = 0; i < SMALL.size() && fits; i++) fits = same(got.get(i), SMALL.get(i).with(e.getKey()));
            if (fits) return e.getValue();
        }
        return null;
    }

    static void failTraining(String message, String expected, String actual) {
        if (!fireIsRight()) {
            R.fail("train_neuron", "Neuron.train makes its guesses with Neuron.fire, which is not right yet: finish the task before this one (neuron_fire) first.");
            return;
        }
        String slip = slip();
        String text = message + " " + (slip != null ? slip
                : "For each example: error = answer - fire(...); then add rate * error * input to each weight, and rate * error to the bias.");
        if (expected == null) R.fail("train_neuron", text); else R.fail("train_neuron", text, expected, actual);
    }

    static String mistakes(double[][] xs, int[] ys, Neuron.Weights w) {
        for (int i = 0; i < xs.length; i++) {
            if (Neuron.fire(xs[i], w.w(), w.bias()) != ys[i]) {
                return Arrays.toString(xs[i]) + " should give " + ys[i];
            }
        }
        return null;
    }

    @Test
    void trainNeuron() {
        R.task("train_neuron", () -> {
            Object[][] sets = {{"AND", TWO, AND}, {"OR", TWO, OR}, {"the late-train days", DAYS, LATE}};
            for (Object[] s : sets) {
                double[][] xs = (double[][]) s[1];
                Neuron.Weights w = Neuron.train(xs, (int[]) s[2], 20, 0.1);
                if (w == null || w.w() == null || w.w().length != xs[0].length) {
                    R.fail("train_neuron", "Every example of " + s[0] + " has " + xs[0].length + " inputs, so the Weights that train returns need " + xs[0].length
                            + " weights, and the bias beside them. " + (w == null ? "You returned null." : "Yours hold " + (w.w() == null ? "none." : w.w().length + ".")));
                    return;
                }
                String wrong = mistakes(xs, (int[]) s[2], w);
                if (wrong != null) {
                    failTraining("After training on " + s[0] + " for 20 epochs the neuron still gets an example wrong: " + wrong + ".", null, null);
                    return;
                }
            }
            for (Small s : SMALL.subList(0, 2)) {
                Neuron.Weights got = s.learners(), want = s.with("");
                if (!fireIsRight() || same(got, want)) continue;   // with a slip in fire, right training ends with other weights too
                String slip = slip();
                R.fail("train_neuron", "The neuron learns, but not with the five steps. Check trained it on " + s.name() + " for " + s.epochs() + (s.epochs() == 1 ? " epoch" : " epochs")
                        + " with rate " + s.rate() + ". " + (slip != null ? slip : s.epochs() > 1 ? "Every epoch must do the same: all examples in their order, one guess each, and nudges of rate × error × input."
                        : "Go through this case with pencil and paper: only the second example, [0, 1], is guessed wrong, so there is exactly one nudge."),
                        "weights " + Arrays.toString(want.w()) + ", bias " + want.bias(), "weights " + Arrays.toString(got.w()) + ", bias " + got.bias());
                return;
            }
            // A rule the check makes up: the neuron must learn it from examples alone.
            Random r = new Random(7);
            double[][] xs = new double[40][4];
            int[] ys = new int[40];
            for (int i = 0; i < xs.length; i++) {
                for (int k = 0; k < 4; k++) xs[i][k] = r.nextInt(3);
                ys[i] = 2 * xs[i][0] - xs[i][1] + xs[i][2] - 0.5 * xs[i][3] > 0.75 ? 1 : 0;
            }
            String wrong = mistakes(xs, ys, Neuron.train(xs, ys, 200, 0.1));
            if (wrong != null) {
                failTraining("The neuron learned AND and OR, but not a new rule from 40 examples (200 epochs): " + wrong
                        + ". Every epoch must go through every example, and every nudge uses that example's own inputs.", null, null);
                return;
            }
            R.pass("train_neuron", "Your neuron learned AND, OR and a rule nobody told it, from examples only. Rosenblatt's 1958 rule, in a dozen lines.");
        });
    }
}
