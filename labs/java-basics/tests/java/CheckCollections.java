import java.lang.reflect.Field;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.TreeMap;

/** Chapter 11: topN in ListTools.java, count in WordCounter.java and the class Visitors. */
public class CheckCollections {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("top_n", CheckCollections::topN),
                L.task("word_counts", CheckCollections::count),
                L.task("visitors", CheckCollections::visitors));
    }

    static void topN() throws Exception {
        L.Fn topN = L.code("ListTools.java").method("topN", "public static List<Integer> topN(List<Integer> numbers, int n)");
        List<List<Integer>> in = List.of(List.of(72, 45, 90, 66), List.of(5, 1), List.of(1, 5, 3), List.of(3, 1), List.of(), List.of(5, 9, 9), List.of(9, 100, 25));
        int[] n = {2, 5, 7, 0, 2, 2, 2};
        List<List<Integer>> want = List.of(List.of(90, 72), List.of(5, 1), List.of(5, 3, 1), List.of(), List.of(), List.of(9, 9), List.of(100, 25));
        for (int i = 0; i < n.length; i++) {
            List<Integer> before = in.get(i);
            List<Integer> right = want.get(i);
            int most = n[i];
            List<Integer> given = new ArrayList<>(before);
            String call = topN.text(before, most);
            Object got;
            try {
                got = topN.call(given, most);
            } catch (L.Threw e) {
                boolean onPurpose = L.onPurpose(e.getCause()) && most > before.size();
                if (!onPurpose && (!(e.getCause() instanceof IndexOutOfBoundsException) || most <= before.size())) throw e;
                L.OUT.print(L.trace(e.getCause()));
                if (onPurpose) throw L.no(call + " stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + ". There are only " + before.size() + " numbers, and asking for more is allowed: then all of them come back.");
                throw L.no(call + " stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + ". There are only " + before.size()
                        + " numbers: take at most as many as the list has, with Math.min.");
            }
            if (!given.equals(before)) {
                throw L.no(call + " changed the list it was given: it is now " + given + ". Sort a copy: new ArrayList<>(numbers).", before, given);
            }
            if (L.same(got, right)) continue;
            List<Integer> small = before.stream().sorted().limit(most).toList();
            String more = L.same(got, small) && right.size() > 1 ? " Those are the smallest first: sort biggest first with Comparator.reverseOrder()."
                    : L.same(got, before.stream().limit(most).toList()) && !before.isEmpty() ? " Those are the first ones of the list, in their old order: sort the copy first."
                    : L.same(got, List.of(9, 5)) ? " The list holds 9 twice, and equal numbers count one by one. (A set keeps only one of each.)"
                    : L.same(got, right.reversed()) && right.size() > 1 ? " The right numbers, the wrong way round: biggest first."
                    : L.same(got, small.reversed()) && right.size() > 1 ? " Those are the smallest ones. Sort the biggest to the front, and then take the first n."
                    : L.same(got, List.of(9, 25)) ? " These were compared like words, letter by letter, and there 9 is more than 100. Compare the numbers themselves."
                    : got == null ? " A list without items is a list too, and null is not."
                    : got instanceof List<?> l && l.size() < right.size() ? " n is " + most + ", and there are " + before.size() + " numbers: " + (most > before.size() ? "then all of them come back." : right.size() + " have to come back.")
                    : got instanceof List<?> l && l.size() > right.size() ? " n is " + most + ": only that many come back." : "";
            throw L.no(call + " gave " + L.show(got) + ", but it should be " + right + "." + more, right, got);
        }
    }

    static void count() throws Exception {
        L.Fn count = L.code("WordCounter.java").method("count", "public static Map<String, Integer> count(List<String> words)");
        List<List<String>> in = List.of(List.of("jelly", "Cookie", "JELLY", "jelly"), List.of(), List.of("a", "B", "b"));
        List<Map<String, Integer>> want = List.of(new TreeMap<>(Map.of("jelly", 3, "cookie", 1)), new TreeMap<>(), new TreeMap<>(Map.of("a", 1, "b", 2)));
        for (int i = 0; i < in.size(); i++) {
            Map<String, Integer> right = want.get(i);
            count.gives(right, got -> {
                if (got == null) return " No words give an empty map, and null is no map at all.";
                if (!(got instanceof Map<?, ?> m) || m.isEmpty()) return "";
                if (right.size() > 1 && m.size() == 1 && m.values().stream().allMatch(v -> L.same(v, 1))) return " Only one word was counted. Is there a return inside the loop, or is the map made there, new for every word?";
                if (m.keySet().stream().anyMatch(k -> k instanceof String s && !s.equals(s.toLowerCase()))) return " Words with capitals are keys of their own: turn each word into small letters first, and use that as the key everywhere.";
                if (m.keySet().equals(right.keySet()) && m.values().stream().allMatch(v -> L.same(v, 1))) return " put replaces the old number: read it first, with getOrDefault(word, 0), and put back one more.";
                if (m.keySet().equals(right.keySet()) && right.entrySet().stream().allMatch(e -> L.same(m.get(e.getKey()), e.getValue() - 1))) return " Every number is one too small: the first time a word comes, its count is 1.";
                return " Every key is a word in small letters, and its value says how many times that word came.";
            }, in.get(i));
        }
    }

    // ---------- Visitors: the learner chooses what the object remembers, so only its four methods are asked ----------

    static void visitors() throws Exception {
        L.Code code = L.code("Visitors.java");
        Day monday = new Day(code);
        monday.look("for a new Visitors(), ");
        for (String name : List.of("Meera", "Arjun", "Zoya", "Arjun")) monday.enter(name);
        for (String name : List.of("Meera", "Meera", "Dev")) monday.leave(name);
        monday.enter("Meera");
        for (String name : List.of("Zoya", "Arjun", "Meera")) monday.leave(name);
        for (String name : List.of("Dev", "Zoya")) monday.enter(name);

        Day tuesday = new Day(code);
        tuesday.begins();
        for (String name : List.of("Zoya", "Arjun", "Meera", "Zoya")) tuesday.enter(name);  // the other way round: no order is right by luck
        monday.stays();
        tuesday.handsOut("sorted", list -> list.sort(null));
        tuesday.handsOut("emptied", List::clear);
        tuesday.leave("Arjun");

        Day busy = new Day(code);  // another one at every Check
        List<String> names = List.of("Anil", "Bela", "Chand", "Divya", "Esha", "Farid", "Gita", "Hari", "Isha");
        Random chance = new Random();
        for (int i = 0; i < 400; i++) {
            String name = names.get(chance.nextInt(names.size()));
            if (chance.nextBoolean()) busy.enter(name);
            else busy.leave(name);
        }
        for (Field f : code.type("Visitors").getDeclaredFields()) {
            if (!f.isSynthetic() && !Modifier.isPrivate(f.getModifiers())) {
                L.note = "One thing to tidy up: write private in front of the field " + f.getName() + ". Then no other class can change it past your methods (chapter 9).";
            }
        }
    }

    static final String ENTER = "public boolean enter(String name)", LEAVE = "public boolean leave(String name)", INSIDE = "public List<String> inside()", PEOPLE = "public int people()";
    static final String PRINTED = " Your code printed the right answer, but it did not give it back: whoever calls a method gets only what comes after return.";

    /** One day at the door: the learner's object, and beside it what it has to know. After every call both are compared. */
    static class Day {
        final L.Code code;
        final Object door;
        final List<String> inside = new ArrayList<>();
        final List<String> all = new ArrayList<>();  // everybody who came, once each
        int cards, cameIn;  // how often enter was called, and how often somebody really came in
        String again = "";  // the last one who went home and came back
        String slip = "";  // what Slips finds in enter or leave, whichever was called last
        boolean refused;  // was the last call an enter for somebody who was inside already?

        Day(L.Code code) {
            this.code = code;
            door = code.make("Visitors");
        }

        void enter(String name) throws Exception {
            boolean right = !inside.contains(name), back = right && all.contains(name);
            cards++;
            say("enter", ENTER, name, right, !right ? " " + name + " is inside already. When the name is there, nothing changes, and the answer is false."
                    : back ? " " + name + " was here before, went home, and comes back now. Only somebody who is inside at this moment cannot come in." : " " + name + " was not inside, so the answer is true.");
            String before = were();
            refused = !right;
            if (right) {
                inside.add(name);
                cameIn++;
                if (back) again = name;
                else all.add(name);
            }
            look(before + ". After enter(\"" + name + "\"), ");
        }

        void leave(String name) throws Exception {
            boolean right = inside.contains(name);
            say("leave", LEAVE, name, right, right ? " " + name + " was inside and goes home now, so the answer is true."
                    : " " + name + (all.contains(name) ? " went home before that" : " did not come today") + ", so nobody with that name can go out.");
            refused = false;
            String before = were();
            inside.remove(name);
            look(before + ". After leave(\"" + name + "\"), ");
        }

        String were() {
            return inside.isEmpty() ? "nobody was inside" : "inside were " + inside;
        }

        /** One of the two calls with a name. The name is a text of its own, as from a card reader: == finds no two of them alike. */
        void say(String method, String shape, String name, boolean right, String why) throws Exception {
            Object got = ask(method, shape, new String(name));
            slip = Slips.legal(L.body(L.source("Visitors.java"), method));
            if (L.same(got, right)) return;
            if (!slip.isEmpty()) why = slip;
            else if (comparesObjects()) why = " A name is found only while it is one and the same object: that is what == asks. To compare what two texts say, write equals (chapter 7).";
            else if (L.printed(right)) why = PRINTED;
            throw L.no(were() + ". Then " + method + "(\"" + name + "\") gave " + L.show(got) + ", but it should be " + right + "." + why, right, got);
        }

        Object ask(String method, String shape, Object... args) {
            L.Fn fn = code.method(method, shape);
            Object got;
            try {
                got = fn.on(door, args);
            } catch (L.Threw e) {
                String why = stopped(e.getCause());
                if (why.isEmpty()) throw e;
                L.OUT.print(L.trace(e.getCause()));
                throw L.no(were() + ". Then " + e.call + " stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + "." + why);
            }
            if (fn.answer == void.class) throw L.no(method + " gives nothing back: its first line says void. It should start with: " + shape + ", and hand its answer back with return.");
            return got;
        }

        String stopped(Throwable e) {
            if (e instanceof java.util.ConcurrentModificationException) return " A loop walks through the list, and its body takes somebody out at the same time. A list takes a name out by itself, without a loop.";
            if (e instanceof UnsupportedOperationException) return " That collection can never change: List.of( ) and its sisters make such ones. An empty one that grows is a new ArrayList<>() or a new HashSet<>().";
            if (e instanceof NullPointerException) {
                for (Field f : code.type("Visitors").getDeclaredFields()) {
                    if (f.isSynthetic() || f.getType().isPrimitive()) continue;
                    f.setAccessible(true);
                    try {
                        if (f.get(door) == null) return " The field " + f.getName() + " is declared, but it is still null: nobody has made a collection for it yet, with = and new.";
                    } catch (IllegalAccessException never) {
                        return "";
                    }
                }
            }
            return "";
        }

        /** Is a name found only when it is the very same object? Asked with a new Visitors. */
        boolean comparesObjects() {
            try {
                L.Code other = code.fresh();
                Object day = other.make("Visitors");
                String name = new String("Anil");
                L.Fn enter = other.method("enter", ENTER);
                return L.same(enter.on(day, name), true) && L.same(enter.on(day, name), false) && L.same(enter.on(day, new String(name)), true);
            } catch (RuntimeException e) {
                return false;
            }
        }

        /** Asks for the list and for the number, and compares both. when: what happened before, as the beginning of a sentence. */
        void look(String when) {
            Object got = ask("inside", INSIDE);
            if (got != null && !(got instanceof List<?>)) {
                String kind = got.getClass().isArray() ? "an array" : got instanceof String ? "a text" : L.article(got.getClass().getSimpleName());
                throw L.no("inside() gives back " + kind + ", and a List<String> was promised. The method should start with: " + INSIDE + ".");
            }
            if (!L.same(got, inside)) throw L.no(when + "inside() gave " + L.show(got) + ", but it should be " + inside + "." + whyInside((List<?>) got), inside, got);
            got = ask("people", PEOPLE);
            if (!L.same(got, all.size())) throw L.no(when + "people() gave " + L.show(got) + ", but it should be " + all.size() + "." + whyPeople(got), all.size(), got);
        }

        String whyInside(List<?> got) {
            if (got == null) return inside.isEmpty() ? " Nobody inside is an empty list, and null is no list at all." : " null is no list at all.";
            if (!slip.isEmpty()) return slip;
            if (L.printed(inside)) return PRINTED;
            for (int i = 0; i < got.size(); i++) {
                if (got.subList(0, i).contains(got.get(i))) return " " + got.get(i) + " stands there twice.";
                if (got.get(i) != null && !(got.get(i) instanceof String)) return " Whoever asks wants the names, and no other objects.";
            }
            if (got.size() == inside.size() && got.toString().equalsIgnoreCase(inside.toString())) return " A name comes out just as it came in, with its capital letter.";
            for (Object name : got) if (!inside.contains(name)) return all.contains(name) ? " " + name + " went home, so that name is no longer on the list." : "";
            if (got.isEmpty()) return " " + inside.getLast() + " is missing. Is the name in a field? What a method makes between its own braces is gone when the method ends.";
            for (String name : inside) if (!got.contains(name)) return " " + name + " is missing.";
            boolean alphabet = got.equals(inside.stream().sorted().toList());
            if (alphabet && Slips.has(Slips.text("Visitors.java"), "\\bTree(Set|Map)\\b|\\bsort")) return " These are the right people from A to Z. The order should be the one in which they came in.";
            if (got.equals(inside.reversed())) return " These are the right people, the wrong way round: who came in first stands first.";
            if (inside.getLast().equals(again)) return " " + again + " went home and came back, and so stands behind everybody who was there all the time.";
            if (refused) return " Whoever is inside already keeps the old place. When enter answers false, nothing changes, the order neither.";
            return " These are the right people, but not in the order in which they came in." + (hashInside() ? " A HashSet and a HashMap keep no order." : "");
        }

        /** Does a collection without an order hold those who are inside, and no other one does? (A HashSet for everybody of the day is a good choice.) */
        boolean hashInside() {
            boolean hash = false;
            for (Field f : code.type("Visitors").getDeclaredFields()) {
                if (f.isSynthetic()) continue;
                f.setAccessible(true);
                try {
                    Object value = f.get(door), names = value instanceof Map<?, ?> m ? m.keySet() : value;
                    if (!(names instanceof java.util.Collection<?> c) || !new HashSet<>(c).equals(new HashSet<>(inside))) continue;
                    if (value.getClass() != HashSet.class && value.getClass() != java.util.HashMap.class) return false;
                    hash = true;
                } catch (IllegalAccessException never) {
                    return false;
                }
            }
            return hash;
        }

        String whyPeople(Object got) {
            if (L.printed(all.size())) return PRINTED;
            if (!slip.isEmpty()) return slip;
            if (all.isEmpty()) return "";
            String who = " " + all + (all.size() == 1 ? " is" : " are") + " all who came today.";
            if (cameIn > all.size() && L.same(got, cameIn)) return who + " " + again + " came in more than once, and is still one person.";
            if (cards > all.size() && L.same(got, cards)) return who + " " + cards + " is how often enter was called. A name that comes again is no new person.";
            if (L.same(got, inside.size())) return who + " " + inside.size() + " is how many are inside now, and whoever went home was here today, too.";
            return who;
        }

        /** A new object is a new day: nobody is inside, and nobody has come. */
        void begins() {
            Object list = ask("inside", INSIDE), number = ask("people", PEOPLE);
            if (L.same(list, inside) && L.same(number, 0)) return;
            throw L.no("a new day begins with a new Visitors(), and nobody has come yet. But its inside() gives " + L.show(list) + " and its people() " + L.show(number) + ": that is what the object of the day before knows." + shared(),
                    new L.Text("[] and 0"), new L.Text(L.show(list) + " and " + L.show(number)));
        }

        /** The object of the day before keeps what it knows. */
        void stays() {
            Object list = ask("inside", INSIDE), number = ask("people", PEOPLE);
            if (L.same(list, inside) && L.same(number, all.size())) return;
            throw L.no("there are two Visitors objects now, one for each day. Since people came to the second one, the first one says " + L.show(list) + " and " + L.show(number) + ", but it should still be " + inside + " and " + all.size() + "." + shared(),
                    new L.Text(inside + " and " + all.size()), new L.Text(L.show(list) + " and " + L.show(number)));
        }

        String shared() {
            for (Field f : code.type("Visitors").getDeclaredFields()) {
                if (Modifier.isStatic(f.getModifiers()) && !f.isSynthetic()) return " The field " + f.getName() + " is static, so it belongs to the class, and all its objects share it. A field without static belongs to one object (chapter 9).";
            }
            return " What one object remembers belongs in its own fields.";
        }

        /** Somebody changes the list that inside() gave them. A list that refuses this is fine, too. */
        @SuppressWarnings("unchecked")
        void handsOut(String what, java.util.function.Consumer<List<String>> change) {
            try {
                change.accept((List<String>) ask("inside", INSIDE));
            } catch (UnsupportedOperationException e) {
                return;
            }
            Object got = ask("inside", INSIDE);
            if (L.same(got, inside)) return;
            throw L.no("somebody asked for inside(), got " + inside + ", and " + what + " that list. Now inside() gives " + L.show(got) + ", but it should still be " + inside + ". Your method hands out the very list that the object works with: two names for one object (chapter 9). private protects only the name of the field.", inside, got);
        }
    }
}
