/** Chapter 4: grade and isLeapYear in Decisions.java. */
public class CheckDecisions {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("grade", CheckDecisions::grade),
                L.task("leap_year", CheckDecisions::leapYear));
    }

    static void grade() throws Exception {
        L.Fn grade = L.code("Decisions.java").method("grade", "public static String grade(int marks)");
        int[] in = {95, 80, 79, 60, 59, 40, 39, 100, 0, 101, -1};
        String[] want = {"A", "A", "B", "B", "C", "C", "F", "A", "F", "Invalid", "Invalid"};
        for (int i = 0; i < in.length; i++) {
            int marks = in[i];
            String right = want[i];
            grade.gives(right, got -> {
                if (got == null) return "";
                if (got.equals("")) return " It still gives back an empty text: return the grade.";
                if (String.valueOf(got).strip().equalsIgnoreCase(right)) return " The letters are right: compare capitals and spaces.";
                if (marks == 95 && got.equals("Invalid")) return " 95 is a good mark, so look at the first if once more. (Does a semicolon stand right behind its brackets? Then its block always runs.)";
                if (marks == 80 || marks == 60 || marks == 40) return " The edge itself belongs to the better grade: use >= and not >.";
                if (marks > 100 || marks < 0) return " Marks below 0 and above 100 are no marks at all: test for them first.";
                if (marks == 95 && (got.equals("B") || got.equals("C"))) return " Java stops at the first condition that is true: test from the highest grade down.";
                return "";
            }, marks);
        }
    }

    static void leapYear() throws Exception {
        L.Fn isLeapYear = L.code("Decisions.java").method("isLeapYear", "public static boolean isLeapYear(int year)");
        int[] in = {2024, 2023, 1900, 2000, 2100, 1600, 2019};
        boolean[] want = {true, false, false, true, false, true, false};
        for (int i = 0; i < in.length; i++) {
            int year = in[i];
            isLeapYear.gives(want[i], got -> year == 1900 || year == 2100 ? " It is divisible by 100 and not by 400, so it is no leap year."
                    : year == 2000 || year == 1600 ? " It is divisible by 400, and that beats the rule about 100."
                    : year == 2024 ? " It is divisible by 4 and not by 100, so it is a leap year."
                    : " It is not divisible by 4, so none of the other rules matter.", year);
        }
    }
}
