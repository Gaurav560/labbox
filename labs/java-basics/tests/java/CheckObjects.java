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

        deposit.on(riya, 500);
        balance(code, riya, 500, "after deposit(500) on a new account", "");
        if (!L.same(getBalance(code, other), 0)) {
            throw L.no("a deposit on one account also changed another account: they share one balance. Is there a static in front of the field balance? A field without static belongs to one object.");
        }
        Object meera = code.make("BankAccount", "Meera");
        deposit.on(meera, 500);
        deposit.on(meera, 100);
        balance(code, meera, 600, "after deposit(500) and deposit(100)", " A deposit adds to the money that is there already.");
        withdraw.on(riya, 200);
        balance(code, riya, 300, "after deposit(500) and withdraw(200)", "");

        for (int bad : new int[] {0, -50}) {
            deposit.refuses(riya, REFUSE, "", bad);
            balance(code, riya, 300, "after the refused deposit(" + bad + ")", " Check first, throw, and only then change the balance.");
        }
        for (int bad : new int[] {1000, 301, 0, -50}) {
            withdraw.refuses(riya, REFUSE, bad > 0 ? " The balance is only 300." : "", bad);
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
        int[][] in = {{0, 0, 3, 4}, {1, 1, 1, 1}, {0, 0, 1, 1}, {1, 1, 2, 2}, {-2, 3, 4, -5}};
        double[] want = {5.0, 0.0, 1.41, 1.41, 10.0};
        for (int i = 0; i < in.length; i++) {
            int[] p = in[i];
            Object from = code.make("Point", p[0], p[1]);
            Object to = code.make("Point", p[2], p[3]);
            Object got = distanceTo.on(from, to);
            if (L.same(got, want[i])) continue;
            double g = got instanceof Number n ? n.doubleValue() : 0;
            String more = want[i] == 5.0 && g == 25 ? " That is the distance squared: take the square root with Math.sqrt."
                    : want[i] == 5.0 && g == 7 ? " That is dx + dy: square each of them first."
                    : want[i] == 1.41 && g == 1 ? " The digits after the dot are gone: divide by 100.0, not by 100."
                    : want[i] == 1.41 && Math.abs(g - 1.41) < 0.01 ? " Round it to two decimals."
                    : L.source("Point.java").contains("^") ? " ^ does not mean \"to the power of\" in Java: write dx * dx, or Math.pow(dx, 2)."
                    : "";
            throw L.no("new Point(" + p[0] + ", " + p[1] + ").distanceTo(new Point(" + p[2] + ", " + p[3] + ")) gave " + L.show(got) + ", but it should be " + want[i] + "." + more, want[i], got);
        }
    }
}
