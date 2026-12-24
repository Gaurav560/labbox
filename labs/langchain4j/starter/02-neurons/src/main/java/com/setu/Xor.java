package com.setu;

import java.util.Arrays;

/** What one neuron cannot learn: run with  mvn -q compile exec:java -Dexec.mainClass=com.setu.Xor */
public class Xor {

    // Two inputs, rain and track work. The train is late when it rains or there is track work, but not both.
    static final double[][] DAYS = {{0, 0}, {1, 0}, {0, 1}, {1, 1}};
    static final int[] LATE = {0, 1, 1, 0};

    public static void main(String[] args) {
        System.out.println("One neuron:");
        for (int epochs : new int[] {10, 1000}) {
            Neuron.Weights one = Neuron.train(DAYS, LATE, epochs, 0.1);
            System.out.println("  after " + epochs + " epochs: weights " + Arrays.toString(one.w()) + ", bias " + one.bias());
        }
        Neuron.Weights one = Neuron.train(DAYS, LATE, 1000, 0.1);
        for (int i = 0; i < DAYS.length; i++) {
            print(i, Neuron.fire(DAYS[i], one.w(), one.bias()));
        }

        System.out.println("Two layers:");
        for (int i = 0; i < DAYS.length; i++) {
            print(i, twoLayers(DAYS[i]));
        }
    }

    /** Three neurons. The first two read the inputs; the third reads only what the first two said. */
    static int twoLayers(double[] day) {
        double any = Neuron.fire(day, new double[] {1, 1}, -0.5);     // fires for rain, for track work, and for both
        double both = Neuron.fire(day, new double[] {1, 1}, -1.5);    // fires only when both are there
        return Neuron.fire(new double[] {any, both}, new double[] {1, -2}, -0.5);   // any, but not both
    }

    static void print(int i, int guess) {
        System.out.println("  " + Arrays.toString(DAYS[i]) + " -> predicted " + guess + ", actual " + LATE[i]
                + (guess == LATE[i] ? "" : "   wrong"));
    }
}
