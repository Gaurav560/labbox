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
                if (String.valueOf(got).replaceAll("[^A-Za-z]", "").equalsIgnoreCase(right)) return " The letters are right: compare capitals, spaces and dots.";
                if (marks == 95 && got.equals("Invalid")) return " 95 is a good mark, so look at the first if once more. (Is there a semicolon right after its brackets? Then its block always runs.)";
                if (marks == 80 || marks == 60 || marks == 40) {
                    return L.same(grade.ask(marks + 1), right) ? " The edge itself belongs to the better grade: use >= and not >." : " " + right + " begins at " + marks + ".";
                }
                if ((marks == 0 || marks == 100) && got.equals("Invalid")) return " 0 and 100 are real marks: only what is below 0 or above 100 is invalid.";
                if (marks > 100 || marks < 0) return " Marks below 0 and above 100 are no marks at all: test for them first.";
                if (marks == 95 && L.same(grade.ask(80), "A")) return " 80 is an A with your code, and 95 is not. An A is for 80 and everything above it: the question is >= 80.";
                if (marks == 95 && (got.equals("B") || got.equals("C"))) return " Java stops at the first condition that is true: test from the highest grade down.";
                if (marks == 79 && got.equals("A") && Slips.has(L.body(source(), "grade"), "\\|\\|")) return " 79 is below 80. With || one true side is enough, and with && both sides have to be true: which one belongs there?";
                return " " + right + " is for marks from " + (right.equals("A") ? "80 to 100" : right.equals("B") ? "60 to 79" : right.equals("C") ? "40 to 59" : "0 to 39") + ".";
            }, marks);
        }
    }

    static void leapYear() throws Exception {
        L.Fn isLeapYear = L.code("Decisions.java").method("isLeapYear", "public static boolean isLeapYear(int year)");
        int[] in = {2024, 2023, 1900, 2000, 2100, 1600, 2019, 1996, 2400, 1800};
        boolean[] want = {true, false, false, true, false, true, false, true, true, false};
        for (int i = 0; i < in.length; i++) {
            int year = in[i];
            isLeapYear.gives(want[i], got -> Slips.has(L.body(source(), "isLeapYear"), "year\\s*/\\s*\\d+\\s*[=!]=") ? " / divides. % gives what is left over. When nothing is left over, as in year % 4 == 0, the number fits."
                    : year % 400 == 0 ? " It is divisible by 400, and that beats the rule about 100."
                    : year % 100 == 0 ? " It is divisible by 100 and not by 400, so it is not a leap year."
                    : year % 4 == 0 ? " It is divisible by 4 and not by 100, so it is a leap year."
                    : " It is not divisible by 4, so none of the other rules matter.", year);
        }
    }

    static String source() {
        return Slips.text("Decisions.java");
    }
}
