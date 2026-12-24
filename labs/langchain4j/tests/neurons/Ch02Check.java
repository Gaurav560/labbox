package com.setu.check;

import java.util.Arrays;
import java.util.Random;

import org.junit.jupiter.api.Test;

import com.setu.Neuron;

class Ch02Check {

    @Test
    void neuronFire() {
        R.task("neuron_fire", () -> {
            Object[][] cases = {
                {new double[] {1, 0}, new double[] {0.5, 0.5}, -0.4, 1},
                {new double[] {1, 1}, new double[] {0.5, -0.5}, 0.0, 0},
                {new double[] {0, 0}, new double[] {0.9, 0.9}, -0.1, 0},
                {new double[] {1, 1, 1}, new double[] {0.2, 0.3, 0.4}, -0.8, 1},
                {new double[] {2, 0}, new double[] {-1, 5}, 1.0, 0}};
            for (Object[] c : cases) {
                int got = Neuron.fire((double[]) c[0], (double[]) c[1], (double) c[2]);
                if (got != (int) c[3]) {
                    String hint = c[2].equals(0.0)
                            ? "Here the total is exactly 0: the neuron fires only when it is greater than 0."
                            : "Add up input times weight for every input, add the bias, and fire when the total is above 0.";
                    R.fail("neuron_fire", "fire(" + Arrays.toString((double[]) c[0]) + ", " + Arrays.toString((double[]) c[1]) + ", " + c[2] + ") is wrong. " + hint,
                            String.valueOf(c[3]), String.valueOf(got));
                    return;
                }
            }
            R.pass("neuron_fire", "A weighted sum and a threshold: every neural network is built from this one calculation.");
        });
    }

    /** train makes its guesses with fire: while fire is wrong, a failed training says nothing about train. */
    static boolean fireIsRight() {
        return Neuron.fire(new double[] {1, 0}, new double[] {0.5, 0.5}, -0.4) == 1
                && Neuron.fire(new double[] {0, 0}, new double[] {0.9, 0.9}, -0.1) == 0
                && Neuron.fire(new double[] {1, 1}, new double[] {0.5, -0.5}, 0.0) == 0;
    }

    static void failTraining(String message) {
        R.fail("train_neuron", fireIsRight() ? message
                : "Neuron.train makes its guesses with Neuron.fire, which is not right yet: finish the task before this one (neuron_fire) first.");
    }

    static boolean near(double a, double b) {
        return Math.abs(a - b) < 1e-6;
    }

    /**
     * One case small enough for pencil and paper: OR, one epoch, rate 0.5, the examples in order. Right weights are exact here
     * ([0, 0.5] and 0.5), and each usual slip ends with other ones. Returns what went wrong, or null.
     */
    static String slip(Neuron.Weights got) {
        double[] w = got.w();
        double b = got.bias();
        if (w.length != 2) {
            return "every example has 2 inputs, so Weights needs 2 weights, and the bias beside them. Yours holds " + w.length + " weights.";
        }
        if (near(w[0], 0) && near(w[1], 0.5) && near(b, 0.5)) {
            return null;
        }
        if (near(w[0], 1) && near(w[1], 1) && near(b, 1.5)) {
            return "your weights change only at the end of the epoch, with all nudges together. Change them after every example, so that the next guess already uses them.";
        }
        if (near(w[0], 0) && b > 0 && near(w[1], b)) {
            return "each of your nudges has the size " + b + ", but `rate` said 0.5. Use the parameter `rate`.";
        }
        if (near(w[0], 0) && near(w[1], 0) && near(b, 0)) {
            return "nothing was learned in this one epoch. Count again how often your outer loop runs: exactly `epochs` times.";
        }
        if (near(w[0], w[1]) && w[0] > 0) {
            return "these are the weights after more than one epoch, or after going through the examples in another order. Go through `xs` from the first example to the last, exactly `epochs` times.";
        }
        return "go through this case with pencil and paper: only the second example, [0, 1], is guessed wrong, so there is exactly one nudge.";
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
            double[][] two = {{0, 0}, {0, 1}, {1, 0}, {1, 1}};
            double[][] days = {{0, 0, 0}, {1, 0, 0}, {0, 1, 0}, {0, 0, 1}, {1, 1, 0}, {1, 0, 1}, {0, 1, 1}, {1, 1, 1}};
            Object[][] sets = {{"AND", two, new int[] {0, 0, 0, 1}}, {"OR", two, new int[] {0, 1, 1, 1}},
                {"the late-train days", days, new int[] {0, 0, 0, 1, 1, 1, 1, 1}}};
            for (Object[] s : sets) {
                Neuron.Weights w = Neuron.train((double[][]) s[1], (int[]) s[2], 20, 0.1);
                String wrong = w == null ? "train returned null" : mistakes((double[][]) s[1], (int[]) s[2], w);
                if (wrong != null) {
                    failTraining("After training on " + s[0] + " for 20 epochs the neuron still gets an example wrong: " + wrong
                            + ". For each example: error = answer - fire(...); then add rate * error * input to each weight, and rate * error to the bias.");
                    return;
                }
            }
            Neuron.Weights small = Neuron.train(two, new int[] {0, 1, 1, 1}, 1, 0.5);
            String slip = fireIsRight() ? slip(small) : null;   // with a slip in fire, right training ends with other weights too
            if (slip != null) {
                R.fail("train_neuron", "The neuron learns, but not with the five steps. Check trained it on OR (the examples [0, 0], [0, 1], [1, 0], [1, 1], in this order) for 1 epoch with rate 0.5: " + slip,
                        "weights [0.0, 0.5], bias 0.5", "weights " + Arrays.toString(small.w()) + ", bias " + small.bias());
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
            Neuron.Weights w = Neuron.train(xs, ys, 200, 0.1);
            String wrong = mistakes(xs, ys, w);
            if (wrong != null) {
                failTraining("The neuron learned AND and OR, but not a new rule from 40 examples (200 epochs): " + wrong
                        + ". Make sure every epoch goes through every example, and updates use that example's own inputs.");
                return;
            }
            R.pass("train_neuron", "Your neuron learned AND, OR and a rule nobody told it, from examples only. Rosenblatt's 1958 rule, in a dozen lines.");
        });
    }
}
