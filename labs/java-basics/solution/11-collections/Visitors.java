import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

// Chapter 11: one day at the door of the library. Who is inside now, and how many different people came?
public class Visitors {
    private final List<String> inside = new ArrayList<>();
    private final Set<String> today = new HashSet<>();

    // Somebody comes in. false, and nothing changes, when they are inside already.
    public boolean enter(String name) {
        if (inside.contains(name)) {
            return false;
        }
        inside.add(name);
        today.add(name);
        return true;
    }

    // Somebody goes out. false when they were not inside.
    public boolean leave(String name) {
        if (!inside.contains(name)) {
            return false;
        }
        inside.remove(name);
        return true;
    }

    // Everybody who is inside now, in the order in which they came in.
    public List<String> inside() {
        return new ArrayList<>(inside);
    }

    // How many different people came today.
    public int people() {
        return today.size();
    }

    public static void main(String[] args) {
        Visitors monday = new Visitors();
        System.out.println(monday.enter("Asha") + " " + monday.enter("Kabir") + " " + monday.enter("Asha"));
        System.out.println(monday.leave("Asha") + " " + monday.leave("Riya") + " " + monday.enter("Asha"));
        System.out.println(monday.inside() + " " + monday.people());
    }
}
