package com.setu.check;

import java.util.Arrays;

import org.junit.jupiter.api.Test;

import com.setu.Attention;

class Ch06Check {

    static double[] ref(double[] s, double t) {
        double max = Arrays.stream(s).map(x -> x / t).max().orElse(0);
        double[] o = new double[s.length];
        double sum = 0;
        for (int i = 0; i < s.length; i++) { o[i] = Math.exp(s[i] / t - max); sum += o[i]; }
        for (int i = 0; i < s.length; i++) o[i] /= sum;
        return o;
    }

    static boolean close(double[] a, double[] b) {
        if (a == null || a.length != b.length) return false;
        for (int i = 0; i < a.length; i++) if (Double.isNaN(a[i]) || Math.abs(a[i] - b[i]) > 1e-9) return false;
        return true;
    }

    @Test
    void softmaxTemperature() {
        R.task("softmax_temperature", () -> {
            double[][] scores = {{4.0, 2.5, 2.0, -1.0}, {1, 1, 1}, {0.5, -0.5}};
            for (double[] s : scores) {
                for (double t : new double[] {1.0, 0.2, 2.0}) {
                    double[] given = s.clone();
                    double[] got = Attention.softmax(given, t);
                    if (!Arrays.equals(given, s)) {
                        R.fail("softmax_temperature", "softmax changed the scores array that it was given. Fill a new array and return that one: the caller may still need the scores.",
                                Arrays.toString(s), Arrays.toString(given));
                        return;
                    }
                    if (!close(got, ref(s, t))) {
                        String hint = t != 1.0 && close(Attention.softmax(s.clone(), 1.0), ref(s, 1.0))
                                ? "Right at temperature 1, wrong at " + t + ": divide every score by the temperature first."
                                : got != null && got.length == s.length && java.util.stream.IntStream.range(0, s.length).allMatch(i -> Math.abs(got[i] - ref(s, t)[i]) < 0.0051)
                                ? "Your numbers are right but rounded, and then they no longer add up to 1. Return them as they are."
                                : "exp of each (score / temperature, minus the largest), each divided by the sum of them.";
                        R.fail("softmax_temperature", "softmax(" + Arrays.toString(s) + ", " + t + ") is wrong. " + hint,
                                Arrays.toString(ref(s, t)), Arrays.toString(got));
                        return;
                    }
                }
            }
            double[] big = Attention.softmax(new double[] {1000, 999}, 1.0);
            if (!close(big, ref(new double[] {1000, 999}, 1.0))) {
                R.fail("softmax_temperature", "With scores 1000 and 999, Math.exp(1000) is Infinity, so the result breaks. Subtract the largest score before Math.exp.",
                        Arrays.toString(ref(new double[] {1000, 999}, 1.0)), Arrays.toString(big));
                return;
            }
            for (double[] wide : new double[][] {{1000, 999}, {1000, 0, 500}}) {
                double[] got = Attention.softmax(wide.clone(), 0.5);
                if (!close(got, ref(wide, 0.5))) {
                    R.fail("softmax_temperature", "softmax(" + Arrays.toString(wide) + ", 0.5) breaks. Divide first, then subtract the largest of the divided values: then no number above 0 goes into Math.exp, however large the scores are.",
                            Arrays.toString(ref(wide, 0.5)), Arrays.toString(got));
                    return;
                }
            }
            double[] low = Attention.softmax(new double[] {-1000, -1001}, 1.0);
            if (!close(low, ref(new double[] {-1000, -1001}, 1.0))) {
                R.fail("softmax_temperature", "With scores -1000 and -1001 the result breaks. The largest of them is -1000, and your search did not find it. Start the search with the first score, not with 0 or Double.MIN_VALUE (that one is the smallest number above zero).",
                        Arrays.toString(ref(new double[] {-1000, -1001}, 1.0)), Arrays.toString(low));
                return;
            }
            R.pass("softmax_temperature", "This is the temperature knob of every chat model: low makes the likeliest word near certain, high spreads the chances.");
        });
    }

    static double[] scores(double[] q, double[][] k, double divisor) {
        double[] s = new double[k.length];
        for (int i = 0; i < k.length; i++) {
            for (int j = 0; j < q.length; j++) s[i] += q[j] * k[i][j];
            s[i] /= divisor;
        }
        return s;
    }

    @Test
    void attentionWeights() {
        R.task("attention_weights", () -> {
            // The second case has three keys of two numbers: only there does the number of keys differ from the vector length.
            double[][] qs = {{1.0, 1.0, 0.0}, {2.0, 0.0}};
            double[][][] ks = {{{1.0, 0.9, 0.1}, {0.1, 0.2, 1.0}, {0.8, 0.7, 0.3}}, {{1.0, 5.0}, {0.0, 3.0}, {2.0, 2.0}}};
            for (int c = 0; c < qs.length; c++) {
                double[] q = qs[c];
                double[][] k = ks[c];
                double[] want = ref(scores(q, k, Math.sqrt(q.length)), 1.0);
                double[] got = Attention.weights(q, k);
                if (!close(got, want)) {
                    if (!close(Attention.softmax(new double[] {2, 1, 0}, 1.0), ref(new double[] {2, 1, 0}, 1.0))) {
                        R.fail("attention_weights", "The last step of Attention.weights is your softmax, which is not right yet: finish the task before this one (softmax_temperature) first.");
                        return;
                    }
                    String hint = close(got, ref(scores(q, k, 1.0), 1.0))
                            ? "Almost: the scaling is missing. Divide each dot product by the square root of the vector length before the softmax."
                            : close(got, ref(scores(q, k, Math.sqrt(k.length)), 1.0))
                                    ? "Here there are " + k.length + " keys of " + q.length + " numbers. Divide by the square root of the vector length (" + q.length + "), not of the number of keys (" + k.length + ")."
                                    : "For each key: its dot product with the query, divided by the square root of the vector length; then softmax of those scores at temperature 1.";
                    R.fail("attention_weights", "Attention.weights(" + Arrays.toString(q) + ", " + Arrays.deepToString(k) + ") is not right. " + hint, Arrays.toString(want), Arrays.toString(got));
                    return;
                }
            }
            R.pass("attention_weights", "Scaled dot-product attention: how each word decides which other words matter, inside every transformer.");
        });
    }
}
