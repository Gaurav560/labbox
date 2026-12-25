import java.util.List;

/** Chapter 13: parseAge and safeSum in Ages.java. */
public class CheckErrors {
    static final String OURS = "InvalidAgeException";

    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("parse_age", CheckErrors::parseAge),
                L.task("safe_sum", CheckErrors::safeSum));
    }

    static void parseAge() throws Exception {
        L.Fn parseAge = L.code("Ages.java").method("parseAge", "public static int parseAge(String text) throws InvalidAgeException");
        String[] good = {"17", "0", "150", " 42 "};
        int[] want = {17, 0, 150, 42};
        for (int i = 0; i < good.length; i++) {
            String text = good[i];
            try {
                parseAge.gives(want[i], got -> "", text);
            } catch (L.Threw e) {
                if (!L.isA(e.getCause(), "NumberFormatException") && !L.isA(e.getCause(), OURS)) throw e;
                L.OUT.print(L.trace(e.getCause()));
                String more = text.startsWith(" ") ? " parseInt does not like spaces: strip() the text first." : text.equals("0") || text.equals("150") ? " From 0 to 150, both ends included." : "";
                throw L.no(parseAge.text(text) + " stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + ", but it should give " + want[i] + "." + more);
            }
        }
        String wrap = " Put parseInt inside try, catch the NumberFormatException, and throw your own exception there.";
        Throwable abc = parseAge.refuses(null, OURS, wrap, "abc");
        if (!(abc.getCause() instanceof NumberFormatException)) {
            throw L.no("parseAge(\"abc\") throws an " + OURS + ", as it should, but its cause is " + (abc.getCause() == null ? "missing" : L.name(abc.getCause()))
                    + ". Give the NumberFormatException you caught as the second argument: new " + OURS + "(message, e).", "NumberFormatException", abc.getCause());
        }
        for (String bad : new String[] {"12.5", ""}) parseAge.refuses(null, OURS, wrap, bad);
        for (String bad : new String[] {"-1", "151"}) parseAge.refuses(null, OURS, " An age is from 0 to 150.", bad);
    }

    /** The values inside the learner's SumResult, for comparing and for the message. */
    record Sum(double total, List<?> bad) {
        @Override
        public String toString() {
            return "total " + total + ", bad [" + L.list(bad.toArray()) + "]";
        }
    }

    static void safeSum() throws Exception {
        L.Code code = L.code("Ages.java");
        L.Fn safeSum = code.method("safeSum", "public static SumResult safeSum(List<String> values)").seenAs(r ->
                new Sum(((Number) code.method("total", "public record SumResult(double total, List<String> bad)").on(r)).doubleValue() + 0.0,
                        code.method("bad", "public record SumResult(double total, List<String> bad)").on(r) instanceof List<?> l ? l : List.of("null")));
        List<List<String>> in = List.of(List.of("10", "x", "2.5", ""), List.of(), List.of("-1", "1.5", "six"), List.of("x", "7", "x"));
        List<Sum> want = List.of(new Sum(12.5, List.of("x", "")), new Sum(0, List.of()), new Sum(0.5, List.of("six")), new Sum(7, List.of("x", "x")));
        for (int i = 0; i < in.size(); i++) {
            Sum right = want.get(i);
            List<String> values = in.get(i);
            safeSum.gives(right, got -> {
                if (!(got instanceof Sum s)) return "";
                if (s.bad().contains("2.5") || s.bad().contains("1.5")) return " A number with a point is a number too: Double.parseDouble reads it, Integer.parseInt does not.";
                if (s.total() == 7 && s.bad().equals(List.of("x"))) return " The x came twice, so it is reported twice.";
                if (s.total() == 10 && s.bad().equals(List.of("x"))) return " After the first bad value nothing more was read. try and catch belong inside the loop, and the catch block lets it go on.";
                if (s.total() == 12 && s.bad().equals(right.bad())) return " The .5 of 2.5 is gone: the total has to be a double, an int cuts it off.";
                if (s.bad().size() > right.bad().size()) return " Only the values that are not numbers are bad.";
                if (s.total() == right.total() && s.bad().size() < right.bad().size()) return " The total is right. Remember each bad value in the catch block, also the empty text.";
                if (s.bad().equals(right.bad()) && s.total() == 2.5) return " That is only the last number: = puts it in the place of the old total, and += adds it.";
                if (s.bad().equals(right.bad()) && s.total() == 2) return " That is how many numbers there are. Add up the numbers themselves.";
                if (s.bad().equals(right.bad()) && Math.abs(s.total() - right.total()) < 1) return " The total was rounded: give it back with its decimals.";
                if (s.bad().equals(right.bad())) return " The bad ones are right. Add each number to the total inside the try block.";
                if (s.total() == right.total() && new java.util.HashSet<>(s.bad()).equals(new java.util.HashSet<>(right.bad()))) return " The bad ones stay in the order in which they came.";
                if (s.total() == right.total()) return " The total is right. The list of the bad ones has each value as it came, with no words of your own.";
                return "";
            }, values);
        }
    }
}
