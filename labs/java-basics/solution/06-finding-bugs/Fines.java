// Chapter 6: finding bugs. Both methods gave a wrong answer; both are repaired.
public class Fines {
    // Positions start at 0. The loop started at 1 and forgot the first fine.
    public static int totalFines(int[] fines) {
        int total = 0;
        for (int i = 0; i < fines.length; i++) {
            total = total + fines[i];
        }
        return total;
    }

    // At the limit the room is 0, and that is no room at all: > and not >=.
    public static boolean canBorrow(int borrowed, int limit) {
        int room = limit - borrowed;
        return room > 0;
    }

    public static void main(String[] args) {
        System.out.println(totalFines(new int[] {10, 20, 30}));
        System.out.println(canBorrow(5, 5));
    }
}
