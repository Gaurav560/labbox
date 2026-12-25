/** Chapter 9: BankAccount.java and Point.java. */
public class CheckObjects {
    static final String DEPOSIT = "public void deposit(int amount)";
    static final String WITHDRAW = "public void withdraw(int amount)";
    static final String REFUSE = "IllegalArgumentException";

    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("bank_account", CheckObjects::bankAccount),
                L.task("point_distance", CheckObjects::pointDistance));
    }

    static void bankAccount() throws Exception {
        L.Code code = L.code("BankAccount.java");
        L.Fn deposit = code.method("deposit", DEPOSIT);
        L.Fn withdraw = code.method("withdraw", WITHDRAW);
        Object riya = code.make("BankAccount", "Riya");
        Object other = code.make("BankAccount", "Kabir");

        good(deposit, riya, 500);
        String field = Slips.has(L.body(L.source("BankAccount.java"), "deposit"), "\\bint\\s+balance\\s*=[^=]") ? " Is there an int in front of balance? That makes a new variable, and the field stays as it was."
                : L.same(getBalance(code, riya), 0) ? " The sum has to be stored in the field balance." : " A deposit adds the amount to the balance.";
        balance(code, riya, 500, "after deposit(500) on a new account", field);
        if (!L.same(getBalance(code, other), 0)) {
            throw L.no("a deposit on one account also changed another account: they share one balance. Is there a static in front of the field balance? A field without static belongs to one object.");
        }
        Object meera = code.make("BankAccount", "Meera");
        good(deposit, meera, 500);
        good(deposit, meera, 100);
        balance(code, meera, 600, "after deposit(500) and deposit(100)", " A deposit adds to the money that is there already.");
        good(deposit, meera, 5000);
        balance(code, meera, 5600, "after deposit(500), deposit(100) and deposit(5000)", " A deposit adds to the money that is there already.");
        good(withdraw, riya, 200);
        balance(code, riya, 300, "after deposit(500) and withdraw(200)", " withdraw takes the amount out of the balance and stores what is left.");

        String zero = " 0 and negative amounts are mistakes by the caller: look for them first, and throw. (A plain return tells nobody.)";
        for (int bad : new int[] {0, -50}) {
            deposit.refuses(riya, REFUSE, zero, bad);
            balance(code, riya, 300, "after the refused deposit(" + bad + ")", " Check first, throw, and only then change the balance.");
        }
        for (int bad : new int[] {1000, 301, 0, -50}) {
            withdraw.refuses(riya, REFUSE, bad > 0 ? " The balance is only 300." : zero, bad);
            balance(code, riya, 300, "after the refused withdraw(" + bad + ")", " Check first, throw, and only then change the balance.");
        }
        try {
            withdraw.on(riya, 300);
        } catch (L.Threw e) {
            if (!L.isA(e.getCause(), REFUSE)) throw e;
            throw L.no("withdraw(300) was refused with a balance of 300. Taking out exactly everything is allowed: only more than the balance is too much.");
        }
        balance(code, riya, 0, "after taking out exactly everything", "");
    }

    /** A good amount that must not be refused. */
    static void good(L.Fn method, Object account, int amount) {
        try {
            method.on(account, amount);
        } catch (L.Threw e) {
            if (!L.isA(e.getCause(), REFUSE)) throw e;
            L.OUT.print(L.trace(e.getCause()));
            throw L.no(e.call + " was refused, and it is a good amount: more than 0. Is the question in the if the wrong way round, or is there a limit that the task does not know?");
        }
    }

    static Object getBalance(L.Code code, Object account) {
        return code.method("getBalance", "public int getBalance()").on(account);
    }

    static void balance(L.Code code, Object account, int want, String when, String more) {
        Object got = getBalance(code, account);
        if (!L.same(got, want)) throw L.no(when + " the balance is " + L.show(got) + ", but it should be " + want + "." + more, want, got);
    }

    static void pointDistance() throws Exception {
        L.Code code = L.code("Point.java");
        L.Fn distanceTo = code.method("distanceTo", "public double distanceTo(Point other)");
        int[][] in = {{0, 0, 3, 4}, {1, 1, 1, 1}, {0, 0, 1, 1}, {1, 1, 2, 2}, {0, 0, 1, 2}, {-2, 3, 4, -5}};
        double[] want = {5.0, 0.0, 1.41, 1.41, 2.24, 10.0};
        for (int i = 0; i < in.length; i++) {
            int[] p = in[i];
            Object from = code.make("Point", p[0], p[1]);
            Object to = code.make("Point", p[2], p[3]);
            Object got = distanceTo.on(from, to);
            if (L.same(got, want[i])) continue;
            double g = got instanceof Number n ? n.doubleValue() : 0;
            String more = L.printed(want[i]) ? " Your code printed the right answer, but it did not give it back: whoever calls a method gets only what comes after return."
                    : want[i] == 5.0 && g == 25 ? " That is the distance squared: take the square root with Math.sqrt."
                    : want[i] == 5.0 && Math.abs(g) == 7 ? " That is dx + dy: square each of them first."
                    : want[i] == 1.41 && g == 1 ? " The digits after the dot are gone: divide by 100.0, not by 100."
                    : want[i] == 1.41 && g == 1.4 ? " That is one decimal. For two: times 100 before Math.round, and divided by 100.0 after it."
                    : want[i] == 1.41 && Math.abs(g - 1.41) < 0.01 ? " Round it to two decimals."
                    : want[i] == 2.24 && g == 2.23 ? " The rest was cut off there: (int) only cuts. Math.round goes to the nearest number, and that is up."
                    : L.source("Point.java").contains("^") ? " ^ does not mean \"to the power of\" in Java: write dx * dx, or Math.pow(dx, 2)."
                    : want[i] == 0 ? " The two points are the same. dx is the difference between this x and the x of the other one, and that is 0 here."
                    : want[i] == 5.0 ? " Square both differences, add the two squares, and take the root of the sum." : "";
            throw L.no("new Point(" + p[0] + ", " + p[1] + ").distanceTo(new Point(" + p[2] + ", " + p[3] + ")) gave " + L.show(got) + ", but it should be " + want[i] + "." + more, want[i], got);
        }
    }
}
