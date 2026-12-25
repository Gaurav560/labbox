import java.util.List;

// Chapter 11: one day at the door of the library. Who is inside now, and how many different people came?
public class Visitors {
    // TODO (task visitors): decide what a Visitors object has to remember, and write the four methods.

    // Somebody comes in. false, and nothing changes, when they are inside already.
    public boolean enter(String name) {
        return false;
    }

    // Somebody goes out. false when they were not inside.
    public boolean leave(String name) {
        return false;
    }

    // Everybody who is inside now, in the order in which they came in.
    public List<String> inside() {
        return List.of();
    }

    // How many different people came today.
    public int people() {
        return 0;
    }

    public static void main(String[] args) {
        Visitors monday = new Visitors();
        System.out.println(monday.enter("Asha") + " " + monday.enter("Kabir") + " " + monday.enter("Asha"));
        System.out.println(monday.leave("Asha") + " " + monday.leave("Riya") + " " + monday.enter("Asha"));
        System.out.println(monday.inside() + " " + monday.people());
    }
}
