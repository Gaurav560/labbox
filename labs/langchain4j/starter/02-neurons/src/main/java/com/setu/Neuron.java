package com.setu;

/** One artificial neuron: inputs times weights, plus a bias; it fires (1) when the sum is above zero. */
public final class Neuron {

    /** What training produces: one weight per input, and the bias. */
    public record Weights(double[] w, double bias) {
    }

    private Neuron() {
    }

    // TODO (task neuron_fire): weigh the inputs, add the bias once, and decide: 1 when the total is greater than 0,
    //   otherwise 0. It must work for any number of inputs.
    public static int fire(double[] inputs, double[] weights, double bias) {
        return 0;
    }

    // TODO (task train_neuron): learn the weights and the bias from the examples, with the perceptron rule (the five
    //   steps in the lesson). xs[k] are the inputs of example k, ys[k] is its right answer.
    //   Go through all the examples `epochs` times, starting from zeros, and return what you learned.
    public static Weights train(double[][] xs, int[] ys, int epochs, double rate) {
        return new Weights(new double[xs[0].length], 0);
    }
}
