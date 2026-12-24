/** Chapter 6: two quiet bugs in Fines.java. */
public class CheckFines {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("fix_total_fines", CheckFines::totalFines),
                L.task("fix_can_borrow", CheckFines::canBorrow));
    }

    static void totalFines() throws Exception {
        L.Fn totalFines = L.code("Fines.java").method("totalFines", "public static int totalFines(int[] fines)");
        int[][] in = {{10, 20, 30}, {50}, {}, {5, 5}, {0, 0, 7}, {1, 2, 3, 4}};
        int[] want = {60, 50, 0, 10, 7, 10};
        for (int i = 0; i < in.length; i++) {
            int[] fines = in[i];
            int right = want[i];
            totalFines.gives(right, got -> {
                if (fines.length < 2) return "";
                if (L.same(got, right - fines[0])) return " The first fine is missing from the total. Print i inside the loop: which positions does it visit?";
                if (L.same(got, right - fines[fines.length - 1])) return " The last fine is missing from the total. Print i inside the loop: which positions does it visit?";
                return "";
            }, fines);
        }
    }

    static void canBorrow() throws Exception {
        L.Fn canBorrow = L.code("Fines.java").method("canBorrow", "public static boolean canBorrow(int borrowed, int limit)");
        int[][] in = {{4, 5}, {5, 5}, {6, 5}, {0, 1}, {0, 0}, {0, 5}};
        boolean[] want = {true, false, false, true, false, true};
        for (int i = 0; i < in.length; i++) {
            int borrowed = in[i][0];
            int limit = in[i][1];
            canBorrow.gives(want[i], got -> borrowed == limit ? " At the limit there is no room left. With " + borrowed + " of " + limit + " books, your comparison is still true, and it should be false."
                    : borrowed < limit ? " There is still room for " + (limit - borrowed) + "."
                    : " That is already over the limit.", borrowed, limit);
        }
    }
}
