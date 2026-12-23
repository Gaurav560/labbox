// Chapter 5: a loop inside a loop prints a label for every place on every shelf.
public class Labels {
    public static void main(String[] args) {
        for (int shelf = 1; shelf <= 3; shelf++) {
            String row = "Shelf " + shelf + ":";
            for (int place = 1; place <= 4; place++) {
                row = row + " " + shelf + "-" + place;
            }
            System.out.println(row);
        }
    }
}
