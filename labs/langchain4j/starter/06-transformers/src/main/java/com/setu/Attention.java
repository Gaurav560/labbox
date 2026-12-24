package com.setu;

/** The two calculations at the heart of a transformer: softmax, and attention. */
public final class Attention {

    private Attention() {
    }

    // TODO (task softmax_temperature): turn scores into probabilities that add up to 1, sharper at a low temperature,
    //   flatter at a high one. The lesson works it out by hand. Scores as large as 1000 must work too, so subtract
    //   the largest one before Math.exp.
    public static double[] softmax(double[] scores, double temperature) {
        return new double[scores.length];
    }

    /** The dot product of two vectors: how much they point the same way. */
    public static double dot(double[] a, double[] b) {
        double sum = 0;
        for (int i = 0; i < a.length; i++) {
            sum += a[i] * b[i];
        }
        return sum;
    }

    // TODO (task attention_weights): how much one word (its query) attends to each word (their keys). Score every key,
    //   then turn the scores into weights that add up to 1 (dot and softmax are in this class).
    public static double[] weights(double[] query, double[][] keys) {
        return new double[keys.length];
    }
}
