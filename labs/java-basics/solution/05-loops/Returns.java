// Chapter 5: the return desk. Some laps are skipped, and one item stops the loop.
public class Returns {
    public static void main(String[] args) {
        int[] daysLate = {3, 0, 12, 40, 5, 7};

        for (int days : daysLate) {
            if (days == 0) {
                continue;
            }
            if (days > 30) {
                System.out.println(days + " days late: call the librarian.");
                break;
            }
            System.out.println(days + " days late: " + days * 2 + " rupees.");
        }
        System.out.println("The desk is free again.");
    }
}
