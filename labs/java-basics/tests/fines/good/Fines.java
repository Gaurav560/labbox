// The correct lateFee, as in the learner's starter: every test must pass on it.
package shelf;

public class Fines {
    /** Rupees for a book returned daysLate days late: 2 a day for the first week, 5 a day after that, at most 100. */
    public static int lateFee(int daysLate) {
        if (daysLate < 0) {
            throw new IllegalArgumentException("days late cannot be negative: " + daysLate);
        }
        int fee;
        if (daysLate <= 7) {
            fee = 2 * daysLate;
        } else {
            fee = 14 + 5 * (daysLate - 7);
        }
        return Math.min(fee, 100);
    }
}
